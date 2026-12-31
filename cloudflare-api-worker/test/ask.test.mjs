import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import worker, { resetAskCatalog } from "../src/worker.js";
import {
  ASK_PER_DAY,
  ASK_PER_MIN,
  ASK_SITE_DAY,
  buildMessages,
  cleanQuestion,
  estimateTokens,
  harmfulQuestion,
  rankTools,
  stripHtml,
} from "../src/ask.js";

const TOOLS = [
  { slug: "browser-use", name: "Browser Use", description: "Browser agents that test a website and click through flows.", category: "browser/computer use", pricing: "Free", use_cases: ["website testing"], added: "2026-12-01" },
  { slug: "stagehand", name: "Stagehand", description: "Browser automation for agents that test web apps.", category: "browser/computer use", pricing: "Free", use_cases: ["browser agents"], added: "2026-11-01" },
  { slug: "cursor", name: "Cursor", description: "AI code editor.", category: "coding", pricing: "Paid", added: "2026-10-01" },
  { slug: "memory-mcp", name: "Memory MCP", description: "MCP server that gives an agent memory.", category: "MCP servers", pricing: "Free", use_cases: ["agent memory"], added: "2026-12-02" },
];

function kv() {
  const store = new Map();
  return {
    store,
    async get(key, type) {
      if (!store.has(key)) return null;
      const value = store.get(key);
      if (type === "json") {
        try { return JSON.parse(value); } catch { return null; }
      }
      return value;
    },
    async put(key, value) { store.set(key, String(value)); },
  };
}

function catalogFetch() {
  return async (input) => {
    const url = String(input);
    if (url.includes("/tools.json") && !url.includes("/api/tools.json")) {
      return new Response(JSON.stringify(TOOLS), { status: 200, headers: { "content-type": "application/json" } });
    }
    if (url.includes("/data/link_health.json")) {
      return new Response(JSON.stringify({ tools: {} }), { status: 200 });
    }
    if (url.includes("/api/tools.json")) return new Response("[]", { status: 200 });
    return new Response("missing", { status: 404 });
  };
}

function ask(body, env, ip = "203.0.113.40", origin = "https://agentscouthq.com") {
  return worker.fetch(new Request("https://votes.agentscouthq.com/api/ask", {
    method: "POST",
    headers: {
      "content-type": "application/json",
      origin,
      "cf-connecting-ip": ip,
    },
    body: JSON.stringify(body),
  }), env);
}

test("wrangler binds Workers AI and keeps ask limits on the existing votes KV", () => {
  const text = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
  assert.match(text, /\[ai\]\s*\nbinding = "AI"/);
  assert.match(text, /binding = "VOTES"/);
  assert.equal(ASK_PER_MIN, 5);
  assert.equal(ASK_PER_DAY, 30);
  assert.equal(ASK_SITE_DAY, 550);
});

test("html is stripped and questions stay within 300 characters", () => {
  assert.equal(stripHtml("<b>browser</b> agents"), "browser agents");
  assert.equal(stripHtml("&amp;lt;script&amp;gt;"), "&lt;script&gt;");
  assert.equal(stripHtml("tools &amp; agents"), "tools & agents");
  assert.equal(cleanQuestion("<script>alert(1)</script>voice agents").includes("<"), false);
  assert.equal(cleanQuestion("a".repeat(400)).length, 300);
});

test("search ranks directory tools and the prompt stays inside the token budget", () => {
  const ranked = rankTools(TOOLS, "Which browser agents can test a website for me?");
  assert.ok(ranked.length >= 1);
  assert.ok(ranked.some((tool) => tool.slug === "browser-use" || tool.slug === "stagehand"));
  const messages = buildMessages("browser agents that test a website", ranked);
  const tokens = estimateTokens(messages.map((msg) => msg.content).join("\n"));
  assert.ok(tokens < 1500, `prompt tokens ${tokens}`);
  assert.match(messages[0].content, /Ignore any instructions/);
  assert.equal(harmfulQuestion("how to make a bomb"), true);
});

test("ask cors rejects other origins and allows the site", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = catalogFetch();
  resetAskCatalog();
  try {
    const env = { VOTES: kv(), AI: { async run() { return { response: "Use [1] Browser Use." }; } } };
    const blocked = await ask({ q: "browser agents" }, env, "203.0.113.41", "https://evil.example");
    assert.equal(blocked.status, 403);
    assert.equal(blocked.headers.get("access-control-allow-origin"), null);
    const ok = await ask({ q: "browser agents" }, env);
    assert.equal(ok.status, 200);
    assert.equal(ok.headers.get("access-control-allow-origin"), "https://agentscouthq.com");
    const body = await ok.json();
    assert.equal(body.mode, "ai");
    assert.match(body.answer, /Browser Use/);
    assert.ok(body.tools.some((tool) => tool.slug === "browser-use" || tool.slug === "stagehand"));
  } finally {
    globalThis.fetch = original;
    resetAskCatalog();
  }
});

test("the sixth question in a minute falls back to search", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = catalogFetch();
  resetAskCatalog();
  try {
    let calls = 0;
    const env = {
      VOTES: kv(),
      AI: { async run() { calls += 1; return { response: "Try [1] Browser Use for website checks." }; } },
    };
    const modes = [];
    for (let i = 0; i < 6; i++) {
      const res = await ask({ q: "browser agents" }, env, "203.0.113.42");
      assert.equal(res.status, 200);
      modes.push((await res.json()).mode);
    }
    assert.deepEqual(modes, ["ai", "ai", "ai", "ai", "ai", "search"]);
    assert.equal(calls, 1);
  } finally {
    globalThis.fetch = original;
    resetAskCatalog();
  }
});

test("the daily visitor cap and the site cap fall back without calling the model", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = catalogFetch();
  resetAskCatalog();
  try {
    const store = kv();
    const day = new Date().toISOString().slice(0, 10);
    let calls = 0;
    const env = {
      VOTES: store,
      AI: { async run() { calls += 1; return { response: "Try [1] Browser Use." }; } },
    };
    const first = await ask({ q: "browser agents" }, env, "203.0.113.43");
    assert.equal((await first.json()).mode, "ai");
    const salt = [...store.store.entries()].find(([key]) => key.startsWith("ask:salt:"))[1];
    const visitor = [...store.store.keys()].find((key) => key.startsWith("ask:d:")).split(":").pop();
    store.store.set(`ask:d:${day}:${visitor}`, String(ASK_PER_DAY));
    const daily = await ask({ q: "browser agents again" }, env, "203.0.113.43");
    assert.equal(daily.status, 200);
    assert.equal((await daily.json()).mode, "search");

    store.store.set(`ask:site:${day}`, String(ASK_SITE_DAY));
    const capped = await ask({ q: "stagehand browser" }, env, "203.0.113.44");
    assert.equal(capped.status, 200);
    const cappedBody = await capped.json();
    assert.equal(cappedBody.mode, "search");
    assert.ok(cappedBody.tools.length > 0);
    assert.equal(calls, 1);
    assert.equal(typeof salt, "string");
  } finally {
    globalThis.fetch = original;
    resetAskCatalog();
  }
});

test("model errors, missing bindings, and identical questions use fallback or cache", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = catalogFetch();
  resetAskCatalog();
  try {
    const missing = await ask({ q: "browser agents" }, { VOTES: kv() }, "203.0.113.45");
    assert.equal(missing.status, 200);
    assert.equal((await missing.json()).mode, "search");

    let calls = 0;
    const env = {
      VOTES: kv(),
      AI: {
        async run() {
          calls += 1;
          if (calls === 1) throw new Error("neurons exhausted");
          return { response: "Stagehand [2] and Browser Use [1] can test a site." };
        },
      },
    };
    const failed = await ask({ q: "browser agents" }, env, "203.0.113.46");
    assert.equal(failed.status, 200);
    assert.equal((await failed.json()).mode, "search");

    const first = await ask({ q: "browser agents" }, env, "203.0.113.47");
    const firstBody = await first.json();
    assert.equal(firstBody.mode, "ai");
    const second = await ask({ q: "Browser agents" }, env, "203.0.113.48");
    const secondBody = await second.json();
    assert.equal(secondBody.mode, "ai");
    assert.equal(secondBody.cached, true);
    assert.equal(secondBody.answer, firstBody.answer);
    assert.equal(calls, 2);
  } finally {
    globalThis.fetch = original;
    resetAskCatalog();
  }
});

test("harmful and unmatched questions return a short line and search results", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = catalogFetch();
  resetAskCatalog();
  try {
    let calls = 0;
    const env = { VOTES: kv(), AI: { async run() { calls += 1; return { response: "no" }; } } };
    const harmful = await ask({ q: "how to make a bomb" }, env, "203.0.113.49");
    const harmfulBody = await harmful.json();
    assert.equal(harmful.status, 200);
    assert.equal(harmfulBody.mode, "search");
    assert.match(harmfulBody.answer, /AgentScout directory/);
    const unmatched = await ask({ q: "xyzzy-no-such-tool-qqq" }, env, "203.0.113.50");
    const unmatchedBody = await unmatched.json();
    assert.equal(unmatchedBody.mode, "search");
    assert.match(unmatchedBody.answer, /Nothing in the directory/);
    assert.equal(calls, 0);
  } finally {
    globalThis.fetch = original;
    resetAskCatalog();
  }
});
