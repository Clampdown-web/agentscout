import test, { describe } from "node:test";
import assert from "node:assert/strict";
import { protect } from "./security.js";
import {
  TEASER_NOTIFY_TO,
  TEASER_SUBJECT,
  handleTeaserSubmit,
  isTeaserSubmission,
  validateTeaserSubmission,
} from "./teaser-submit.js";
import { handlePromptSubmit } from "./prompt-submit.js";

function fakeKv() {
  const store = new Map();
  return {
    store,
    async put(key, value, options) {
      store.set(key, { value, options });
    },
    async get(key) {
      return store.has(key) ? store.get(key).value : null;
    },
  };
}

function teaserBody(overrides = {}) {
  return {
    type: "teaser",
    report: "mcp",
    target: "https://mcp.example.com/mcp",
    email: "maker@example.com",
    company: "",
    referrer: "https://news.example/from",
    turnstileToken: "good",
    ...overrides,
  };
}

function limiter(max = 10) {
  const counts = new Map();
  return {
    async limit({ key }) {
      const n = (counts.get(key) || 0) + 1;
      counts.set(key, n);
      return { success: n <= max };
    },
  };
}

function turnstileEnv(extra = {}) {
  return {
    IMAGE_WRITE: limiter(10),
    IMAGE_READ: limiter(120),
    TURNSTILE_SECRET: "turnstile-secret",
    ...extra,
  };
}

function post(body, headers = {}) {
  return new Request("https://api.agentscouthq.com/submit", {
    method: "POST",
    headers: {
      "content-type": "text/plain",
      origin: "https://agentscouthq.com",
      "cf-connecting-ip": "203.0.113.10",
      ...headers,
    },
    body: JSON.stringify(body),
  });
}

async function withSiteverify(impl, fn) {
  const original = globalThis.fetch;
  globalThis.fetch = async (url, opts = {}) => {
    const raw = opts.body;
    const params = raw && typeof raw.get === "function" ? raw : new URLSearchParams(String(raw || ""));
    return impl(params, String(url));
  };
  try {
    await fn();
  } finally {
    globalThis.fetch = original;
  }
}

function siteverifyOk(params) {
  const token = params.get("response");
  if (token === "good") {
    return new Response(JSON.stringify({ success: true, hostname: "agentscouthq.com", action: "submit" }));
  }
  return new Response(JSON.stringify({ success: false, hostname: "agentscouthq.com", "error-codes": ["invalid-input-response"] }));
}

describe("teaser requests", { concurrency: false }, () => {
  test("valid MCP teaser is stored and forwarded, not treated as a tool listing", async () => {
    const kv = fakeKv();
    const sent = [];
    await withSiteverify(siteverifyOk, async () => {
      const result = await handleTeaserSubmit(
        teaserBody(),
        kv,
        1795019000000,
        async (message) => { sent.push(message); },
        turnstileEnv(),
        post(teaserBody()),
      );
      assert.equal(result.handled, true);
      assert.equal(result.status, 200);
      assert.equal(result.body.ok, true);
      assert.equal(result.body.type, "teaser");
      assert.equal(kv.store.size, 1);
      const [key, row] = [...kv.store.entries()][0];
      assert.equal(key.startsWith("teaser:"), true);
      const record = JSON.parse(row.value);
      assert.equal(record.report, "mcp");
      assert.equal(record.email, "maker@example.com");
      assert.equal(record.fulfill, "Email a basic score and one finding.");
      assert.equal(sent.length, 1);
      assert.equal(TEASER_NOTIFY_TO, "support@agentscouthq.com");
      assert.equal(sent[0].to, TEASER_NOTIFY_TO);
      assert.equal(sent[0].subject, TEASER_SUBJECT);
      assert.match(sent[0].text, /Requester email: maker@example.com/);
      assert.equal(sent.some((message) => message.to === "maker@example.com"), false);
      assert.deepEqual(result.body, {
        ok: true,
        type: "teaser",
        key,
        report: "mcp",
        emailSent: true,
        receiptSent: false,
        delivery: "Delivered within 2 business days",
      });
      assert.equal(/instant result/.test(sent[0].text), false);
    });
  });

  test("valid AI visibility teaser stores a domain", async () => {
    const kv = fakeKv();
    const sent = [];
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ report: "visibility", target: "https://www.Example.com/path" });
      const result = await handleTeaserSubmit(body, kv, Date.now(), async (message) => { sent.push(message); }, turnstileEnv(), post(body));
      assert.equal(result.status, 200);
      assert.deepEqual(sent.map((message) => message.to), ["support@agentscouthq.com"]);
      assert.equal(sent.some((message) => message.to === body.email), false);
      const record = JSON.parse([...kv.store.values()][0].value);
      assert.equal(record.report, "visibility");
      assert.equal(record.target, "example.com");
    });
  });

  test("support notification failure still stores the request and sends no requester email", async () => {
    const kv = fakeKv();
    const attempts = [];
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody();
      const result = await handleTeaserSubmit(body, kv, Date.now(), async (message) => {
        attempts.push(message.to);
        throw new Error("mail unavailable");
      }, turnstileEnv(), post(body));
      assert.equal(result.status, 200);
      assert.equal(result.body.ok, true);
      assert.equal(result.body.emailSent, false);
      assert.equal(result.body.receiptSent, false);
      assert.equal(kv.store.size, 1);
      assert.deepEqual(attempts, ["support@agentscouthq.com"]);
    });
  });

  test("missing email is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ email: "" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
      assert.match(result.body.error, /email/i);
    });
  });

  test("invalid email is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ email: "not-an-email" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
      assert.match(result.body.error, /valid email/i);
    });
  });

  test("missing report type is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ report: "" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
      assert.match(result.body.error, /report type/i);
    });
  });

  test("invalid report type is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ report: "bundle" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
      assert.match(result.body.error, /MCP or AI visibility/i);
    });
  });

  test("missing MCP target is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ target: "" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
      assert.match(result.body.error, /MCP server URL/i);
    });
  });

  test("invalid MCP target is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ target: "ftp://example.com/mcp" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
    });
  });

  test("localhost MCP target is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ target: "http://127.0.0.1/mcp" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
    });
  });

  test("missing visibility domain is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ report: "visibility", target: "" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
      assert.match(result.body.error, /website domain/i);
    });
  });

  test("invalid visibility domain is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ report: "visibility", target: "not a domain" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
    });
  });

  test("overlong email is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ email: `${"a".repeat(110)}@example.com` });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
    });
  });

  test("honeypot company field is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ company: "Acme Bot" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 400);
      assert.equal(result.body.error, "Could not accept that request.");
    });
  });

  test("missing Turnstile token is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ turnstileToken: "" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 403);
      assert.equal(result.body.error, "Bot check failed.");
    });
  });

  test("failed Turnstile verify is rejected", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody({ turnstileToken: "nope" });
      const result = await handleTeaserSubmit(body, fakeKv(), Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 403);
    });
  });

  test("Turnstile stays fail-closed when TURNSTILE_ENABLED is unset", async () => {
    const kv = fakeKv();
    const inner = [];
    const worker = protect({
      async fetch(request, env) {
        inner.push(env.TEASER_TURNSTILE_OK === true);
        const body = await request.json();
        const teaser = await handleTeaserSubmit(body, kv, Date.now(), null, env, request);
        if (teaser.handled) return Response.json(teaser.body, { status: teaser.status });
        return Response.json({ ok: true, tool: true });
      },
    });
    await withSiteverify(siteverifyOk, async () => {
      const missing = await worker.fetch(post(teaserBody({ turnstileToken: "" })), turnstileEnv());
      assert.equal(missing.status, 403);
      const bad = await worker.fetch(post(teaserBody({ turnstileToken: "nope" })), turnstileEnv());
      assert.equal(bad.status, 403);
      const ok = await worker.fetch(post(teaserBody()), turnstileEnv());
      assert.equal(ok.status, 200);
      const payload = await ok.json();
      assert.equal(payload.type, "teaser");
      assert.deepEqual(inner, [true]);
    });
  });

  test("tool and prompt submissions are not handled here", async () => {
    const tool = await handleTeaserSubmit({ type: "new", email: "maker@example.com" }, fakeKv());
    assert.equal(tool.handled, false);
    const prompt = await handleTeaserSubmit({ type: "prompt", email: "maker@example.com" }, fakeKv());
    assert.equal(prompt.handled, false);
    const promptStill = await handlePromptSubmit({ type: "new" }, fakeKv());
    assert.equal(promptStill.handled, false);
  });

  test("existing /submit without type teaser still skips Turnstile when the flag is unset", async () => {
    const worker = protect({
      async fetch() {
        return Response.json({ ok: true });
      },
    });
    const res = await worker.fetch(post({ name: "Widget", type: "new" }), {
      IMAGE_WRITE: limiter(10),
      IMAGE_READ: limiter(120),
    });
    assert.equal(res.status, 200);
  });

  test("missing KV fails closed", async () => {
    await withSiteverify(siteverifyOk, async () => {
      const body = teaserBody();
      const result = await handleTeaserSubmit(body, null, Date.now(), null, turnstileEnv(), post(body));
      assert.equal(result.status, 503);
    });
  });

  test("github repo URLs are accepted for MCP teasers", async () => {
    const checked = validateTeaserSubmission(teaserBody({ target: "https://github.com/example/mcp-server" }));
    assert.equal(checked.ok, true);
    assert.equal(isTeaserSubmission(teaserBody()), true);
  });
});
