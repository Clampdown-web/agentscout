import test from "node:test";
import assert from "node:assert/strict";
import { cleanReason, modelText, validatePicks } from "../src/logic.js";
import {
  DEFAULTS,
  isSimpleQuestion,
  planModels,
  readConfig,
  resolveOverride,
  runModelChain,
} from "../src/route.js";
import worker from "../src/worker.js";

const candidates = [
  { slug: "cline", name: "Cline", category: "coding", description: "Coding agent that runs as a VS Code extension.", use_cases: ["write code"] },
  { slug: "kilo-code", name: "Kilo Code", category: "coding", description: "Coding agent for VS Code, JetBrains, and the command line.", use_cases: ["write code"] },
  { slug: "roo-code", name: "Roo Code", category: "coding", description: "Coding agent for VS Code that plans and edits a project.", use_cases: ["write code"] },
  { slug: "continue", name: "Continue", category: "coding", description: "Coding assistant for VS Code and JetBrains.", use_cases: ["write code"] },
  { slug: "scrapling", name: "Scrapling", category: "browser/computer use", description: "Python web-scraping framework.", use_cases: ["research the web"] },
];

const picksJson = JSON.stringify({
  picks: [
    { slug: "cline", reason: "Coding agent that runs as a VS Code extension." },
    { slug: "kilo-code", reason: "Coding agent for VS Code and the command line." },
    { slug: "roo-code", reason: "Coding agent for VS Code that plans and edits." },
    { slug: "continue", reason: "Coding assistant for VS Code and JetBrains." },
  ],
});

test("sitewide daily cap defaults to 800 and the paid cap stays 500", () => {
  const config = readConfig({});
  assert.equal(config.dailyCap, 800);
  assert.equal(config.paidCap, 500);
  assert.equal(readConfig({ ASK_DAILY_CAP: "800", ASK_PAID_CAP: "500" }).dailyCap, 800);
  assert.equal(readConfig({ ASK_PAID_CAP: "500" }).paidCap, 500);
  assert.equal(config.fallbackModel, "@cf/openai/gpt-oss-20b");
  assert.equal(config.simpleTimeoutMs, 3600);
  assert.equal(config.totalTimeoutMs, 7000);
  assert.equal(config.fallbackTimeoutMs, 1200);
  assert.equal(config.simpleTimeoutMs + config.fallbackTimeoutMs <= config.totalTimeoutMs, true);
});

test("short strong questions route to Granite and hard questions route to DeepSeek", () => {
  const config = readConfig({});
  assert.equal(isSimpleQuestion("coding agent for VS Code", candidates, config), true);
  assert.deepEqual(planModels("coding agent for VS Code", candidates, config).chain, [DEFAULTS.simpleModel, DEFAULTS.fallbackModel]);
  const hard = planModels("coding agent for VS Code that can also review pull requests", candidates, config);
  assert.equal(hard.kind, "hard");
  assert.deepEqual(hard.chain, [DEFAULTS.hardModel, DEFAULTS.fallbackModel, DEFAULTS.simpleModel]);
  const weak = planModels("something odd", candidates, config);
  assert.equal(weak.kind, "hard");
});

test("paid cap routes every question to Granite", () => {
  const config = readConfig({});
  const plan = planModels("coding agent for VS Code that can also review pull requests", candidates, config, { paidCapped: true });
  assert.equal(plan.kind, "paid-cap");
  assert.deepEqual(plan.chain, [config.simpleModel]);
});

test("override is ignored unless the secret matches", () => {
  const config = readConfig({});
  const request = new Request("https://agentscouthq.com/api/ask-scout", {
    headers: { "X-Ask-Model": "deepseek", "X-Ask-Token": "secret-token" },
  });
  assert.equal(resolveOverride(request, {}, config), "");
  assert.equal(resolveOverride(request, { ASK_OVERRIDE_TOKEN: "other-token" }, config), "");
  assert.equal(resolveOverride(request, { ASK_OVERRIDE_TOKEN: "secret-token" }, config), config.hardModel);
});

test("one hard answer reserves the paid cap once even if GPT OSS is the fallback", async () => {
  const config = readConfig({});
  let reserves = 0;
  const ai = {
    async run(model) {
      if (model === config.hardModel) throw new Error("model-down");
      return { response: picksJson };
    },
  };
  const answered = await runModelChain({
    ai,
    question: "hard question",
    candidates,
    config,
    chain: [config.hardModel, config.fallbackModel, config.simpleModel],
    reservePaid: async () => {
      reserves += 1;
      return true;
    },
  });
  assert.equal(reserves, 1);
  assert.equal(answered.model, config.fallbackModel);
});

test("fallback chain uses GPT OSS after DeepSeek fails, then Granite", async () => {
  const config = readConfig({ ASK_TIMEOUT_HARD_MS: "50", ASK_TIMEOUT_FALLBACK_MS: "50", ASK_TIMEOUT_SIMPLE_MS: "50" });
  const seen = [];
  const ai = {
    async run(model) {
      seen.push(model);
      if (model !== config.simpleModel) throw new Error("model-down");
      return { response: picksJson };
    },
  };
  const answered = await runModelChain({
    ai,
    question: "hard question",
    candidates,
    config,
    chain: [config.hardModel, config.fallbackModel, config.simpleModel],
  });
  assert.deepEqual(seen, [config.hardModel, config.fallbackModel, config.simpleModel]);
  assert.equal(answered.model, config.simpleModel);
  assert.equal(answered.picks.length, 4);
});

test("reasoning tags and license boilerplate are stripped before picks are trusted", () => {
  const raw = `<think>internal plan</think>${JSON.stringify({
    picks: [
      { slug: "cline", reason: "MIT-licensed coding agent that runs as a VS Code extension." },
      { slug: "kilo-code", reason: "Coding agent for VS Code and the command line." },
      { slug: "roo-code", reason: "Coding agent for VS Code that plans and edits." },
      { slug: "continue", reason: "Coding assistant for VS Code and JetBrains." },
      { slug: "not-a-candidate", reason: "Should be dropped." },
    ],
  })}`;
  const picks = validatePicks(raw, candidates);
  assert.equal(picks.length, 4);
  assert.equal(picks[0].reason.includes("MIT"), false);
  assert.equal(cleanReason("<think>nope</think> Coding agent").includes("think"), false);
  assert.match(modelText({ choices: [{ message: { content: picksJson } }] }), /cline/);
});

test("worker returns four picks and a debug model field", async () => {
  const store = new Map();
  globalThis.caches = {
    default: {
      async match(key) { return store.get(String(key)) || null; },
      async put(key, value) { store.set(String(key), value); },
    },
  };
  const env = {
    AI: { async run() { return { response: picksJson }; } },
    ASK_CAP: {
      idFromName() { return "id"; },
      get() {
        return {
          async fetch(_url, init) {
            const body = JSON.parse(init.body);
            if (body.action === "paid-status") return Response.json({ ok: true, paid: 0, capped: false });
            return Response.json({ ok: true });
          },
        };
      },
    },
  };
  const request = new Request("https://agentscouthq.com/api/ask-scout", {
    method: "POST",
    headers: { Origin: "https://agentscouthq.com", "content-type": "application/json" },
    body: JSON.stringify({ question: "coding agent for VS Code", candidates }),
  });
  const response = await worker.fetch(request, env, { waitUntil() {} });
  const data = await response.json();
  assert.equal(response.status, 200);
  assert.equal(data.picks.length, 4);
  assert.equal(data.source, "ai");
  assert.equal(data.model, DEFAULTS.simpleModel);
});

const threePicksJson = JSON.stringify({
  picks: [
    { slug: "cline", reason: "Coding agent that runs as a VS Code extension." },
    { slug: "kilo-code", reason: "Coding agent for VS Code and the command line." },
    { slug: "roo-code", reason: "Coding agent for VS Code that plans and edits." },
  ],
});

function mockEnv(run) {
  const store = new Map();
  globalThis.caches = {
    default: {
      async match(key) { return store.get(String(key)) || null; },
      async put(key, value) { store.set(String(key), value); },
    },
  };
  return {
    AI: { run },
    ASK_TIMEOUT_MS: "400",
    ASK_TIMEOUT_HARD_MS: "50",
    ASK_TIMEOUT_FALLBACK_MS: "50",
    ASK_TIMEOUT_SIMPLE_MS: "50",
    ASK_CAP: {
      idFromName() { return "id"; },
      get() {
        return {
          async fetch(_url, init) {
            const body = JSON.parse(init.body);
            if (body.action === "paid-status") return Response.json({ ok: true, paid: 0, capped: false });
            return Response.json({ ok: true });
          },
        };
      },
    },
  };
}

function askRequest(question = "coding agent for VS Code") {
  return new Request("https://agentscouthq.com/api/ask-scout", {
    method: "POST",
    headers: { Origin: "https://agentscouthq.com", "content-type": "application/json" },
    body: JSON.stringify({ question, candidates }),
  });
}

test("three valid model picks are topped up from keyword ranking", async () => {
  const env = mockEnv(async () => ({ response: threePicksJson }));
  const response = await worker.fetch(askRequest(), env, { waitUntil() {} });
  const data = await response.json();
  assert.equal(response.status, 200);
  assert.equal(data.picks.length, 4);
  assert.equal(data.source, "ai");
  assert.deepEqual(data.picks.slice(0, 3).map((row) => row.slug), ["cline", "kilo-code", "roo-code"]);
  assert.equal(data.picks[3].slug, "continue");
  assert.ok(candidates.some((row) => row.slug === data.picks[3].slug));
});

test("a model timeout falls through to a 200 keyword answer", async () => {
  const env = mockEnv(() => new Promise((resolve) => setTimeout(() => resolve({ response: picksJson }), 250)));
  const response = await worker.fetch(askRequest(), env, { waitUntil() {} });
  const data = await response.json();
  assert.equal(response.status, 200);
  assert.equal(data.picks.length, 4);
  assert.equal(data.source, "keyword");
  assert.ok(data.picks.every((row) => candidates.some((candidate) => candidate.slug === row.slug)));
});

test("invalid model JSON falls through to a 200 keyword answer", async () => {
  const env = mockEnv(async () => ({ response: "not json at all" }));
  const response = await worker.fetch(askRequest(), env, { waitUntil() {} });
  const data = await response.json();
  assert.equal(response.status, 200);
  assert.equal(data.picks.length, 4);
  assert.equal(data.source, "keyword");
  assert.notEqual(data.error, "invalid-ai");
});
