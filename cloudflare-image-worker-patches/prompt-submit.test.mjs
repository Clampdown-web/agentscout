import test, { describe } from "node:test";
import assert from "node:assert/strict";
import {
  PROMPT_CATEGORIES,
  PROMPT_KEY_PREFIX,
  PROMPT_NOTIFY_TO,
  PROMPT_SUBJECT,
  buildPromptNotificationEmail,
  handlePromptSubmit,
  isPromptSubmission,
  validatePromptSubmission,
} from "./prompt-submit.js";

/** Minimal Workers KV stand-in: put/get backed by a Map. */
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

/** The exact shape the prompt form (submit.html?type=prompt, PR #160) posts. */
function promptBody(overrides = {}) {
  return {
    name: "Debug a failing test",
    website: "",
    github: "",
    category: "coding-agents",
    pricing: "Free",
    desc: "A prompt that walks a coding agent through a failing test.",
    prompt: "You are a senior engineer. Read the failing test output, find the root cause, and propose the smallest fix.",
    works_with: "Claude, Cursor",
    email: "maker@example.com",
    x: "maker",
    newsletter_optin: "no",
    company: "",
    type: "prompt",
    tool: "",
    how_found: "X (Twitter)",
    found: "X (Twitter)",
    found_other: "",
    turnstileToken: "test-token",
    ...overrides,
  };
}

function toolBody(overrides = {}) {
  return {
    name: "Some Tool",
    website: "",
    github: "",
    category: "MCP servers",
    pricing: "Free",
    desc: "A tool.",
    email: "maker@example.com",
    x: "",
    newsletter_optin: "no",
    company: "",
    type: "new",
    tool: "",
    how_found: "X (Twitter)",
    found: "X (Twitter)",
    found_other: "",
    turnstileToken: "test-token",
    ...overrides,
  };
}

describe("prompt submissions", { concurrency: false }, () => {
  test("prompt accepted without website, stored under prompt: prefix, never as a tool listing", async () => {
    const kv = fakeKv();
    const result = await handlePromptSubmit(promptBody(), kv, 1795019000000);
    assert.equal(result.handled, true);
    assert.equal(result.status, 200);
    assert.equal(result.body.ok, true);
    assert.equal(result.body.type, "prompt");
    assert.equal(kv.store.size, 1);
    const [key, stored] = [...kv.store.entries()][0];
    assert.ok(key.startsWith(PROMPT_KEY_PREFIX), key);
    assert.ok(!key.startsWith("sub:"), key);
    const record = JSON.parse(stored.value);
    assert.equal(record.type, "prompt");
    assert.equal(record.subject, PROMPT_SUBJECT);
    assert.equal(record.title, "Debug a failing test");
    assert.equal(record.category, "coding-agents");
    assert.match(record.prompt, /senior engineer/);
    assert.equal(record.works_with, "Claude, Cursor");
    assert.equal(record.website, "");
    assert.equal(record.ts, 1795019000);
    assert.ok(stored.options.expirationTtl > 0);
  });

  test("each prompt category is accepted", async () => {
    for (const category of PROMPT_CATEGORIES) {
      const kv = fakeKv();
      const result = await handlePromptSubmit(promptBody({ category }), kv);
      assert.equal(result.status, 200, category);
    }
  });

  test("a stored prompt emails support@ once, subject 'Prompt submission', user text escaped", async () => {
    const kv = fakeKv();
    const sent = [];
    const mailer = async (message) => { sent.push(message); };
    const result = await handlePromptSubmit(
      promptBody({ name: "Fix <script>alert(1)</script> tests", prompt: "Use <b>bold</b> & quotes \"here\"." }),
      kv, Date.now(), mailer,
    );
    assert.equal(result.status, 200);
    assert.equal(result.body.emailSent, true);
    assert.equal(sent.length, 1);
    const [message] = sent;
    assert.equal(message.to, PROMPT_NOTIFY_TO);
    assert.equal(message.subject, PROMPT_SUBJECT);
    assert.equal(message.subject, "Prompt submission");
    // HTML part: user markup is escaped, never raw.
    assert.ok(!message.html.includes("<script>"), message.html);
    assert.ok(message.html.includes("&lt;script&gt;alert(1)&lt;/script&gt;"), message.html);
    assert.ok(message.html.includes("&lt;b&gt;bold&lt;/b&gt; &amp; quotes &quot;here&quot;."), message.html);
    // Text part: same fields, plain text.
    assert.match(message.text, /Title: Fix <script>alert\(1\)<\/script> tests/);
    assert.match(message.text, /Stored key: prompt:/);
    assert.match(message.text, /Category: coding-agents/);
    assert.match(message.text, /^Referrer: $/m);
    // The builder agrees with what the handler sent.
    const record = JSON.parse([...kv.store.values()][0].value);
    assert.deepEqual(message, buildPromptNotificationEmail(record, [...kv.store.keys()][0]));
  });

  test("a rejected prompt sends no email", async () => {
    const kv = fakeKv();
    const sent = [];
    const result = await handlePromptSubmit(promptBody({ prompt: "   " }), kv, Date.now(), async (m) => { sent.push(m); });
    assert.equal(result.status, 400);
    assert.equal(sent.length, 0);
    assert.equal(kv.store.size, 0);
  });

  test("missing or invalid maker email is rejected with 400 and nothing stored", async () => {
    for (const [email, error] of [
      ["", "Please add your maker email."],
      ["   ", "Please add your maker email."],
      [undefined, "Please add your maker email."],
      ["not-an-email", "Please add a valid email."],
      ["maker@example", "Please add a valid email."],
    ]) {
      const kv = fakeKv();
      const sent = [];
      const result = await handlePromptSubmit(
        promptBody({ email }), kv, Date.now(), async (m) => { sent.push(m); },
      );
      assert.equal(result.status, 400, String(email));
      assert.equal(result.body.error, error, String(email));
      assert.equal(kv.store.size, 0, String(email));
      assert.equal(sent.length, 0, String(email));
    }
  });

  test("a mailer failure still stores the prompt and returns 200 with emailSent false", async () => {
    const kv = fakeKv();
    const result = await handlePromptSubmit(promptBody(), kv, Date.now(), async () => { throw new Error("mail down"); });
    assert.equal(result.status, 200);
    assert.equal(result.body.ok, true);
    assert.equal(result.body.emailSent, false);
    assert.equal(kv.store.size, 1);
  });

  test("no mailer configured: prompt still stored, emailSent false", async () => {
    const kv = fakeKv();
    const result = await handlePromptSubmit(promptBody(), kv);
    assert.equal(result.status, 200);
    assert.equal(result.body.emailSent, false);
    assert.equal(kv.store.size, 1);
  });

  test("tool and update submissions never trigger the prompt email", async () => {
    const kv = fakeKv();
    const sent = [];
    const mailer = async (message) => { sent.push(message); };
    const tool = await handlePromptSubmit(toolBody({ website: "https://example.com/" }), kv, Date.now(), mailer);
    assert.equal(tool.handled, false);
    const update = await handlePromptSubmit(
      toolBody({ type: "update", tool: "some-tool", website: "https://example.com/" }), kv, Date.now(), mailer,
    );
    assert.equal(update.handled, false);
    assert.equal(sent.length, 0);
    assert.equal(kv.store.size, 0);
  });

  test("bad prompt category rejected with 400 and nothing stored", async () => {
    const kv = fakeKv();
    const result = await handlePromptSubmit(promptBody({ category: "MCP servers" }), kv);
    assert.equal(result.handled, true);
    assert.equal(result.status, 400);
    assert.match(result.body.error, /category/i);
    assert.equal(kv.store.size, 0);
  });

  test("empty prompt rejected with 400 and nothing stored", async () => {
    const kv = fakeKv();
    const result = await handlePromptSubmit(promptBody({ prompt: "   " }), kv);
    assert.equal(result.status, 400);
    assert.match(result.body.error, /prompt/i);
    assert.equal(kv.store.size, 0);
  });

  test("missing title rejected with 400", async () => {
    const kv = fakeKv();
    const result = await handlePromptSubmit(promptBody({ name: "" }), kv);
    assert.equal(result.status, 400);
    assert.match(result.body.error, /title/i);
    assert.equal(kv.store.size, 0);
  });

  test("prompt longer than the form limit rejected with 400", async () => {
    const kv = fakeKv();
    const result = await handlePromptSubmit(promptBody({ prompt: "x".repeat(2001) }), kv);
    assert.equal(result.status, 400);
    assert.equal(kv.store.size, 0);
  });

  test("a website, when given, must be http/https", async () => {
    const kv = fakeKv();
    const bad = await handlePromptSubmit(promptBody({ website: "ftp://example.com/x" }), kv);
    assert.equal(bad.status, 400);
    assert.equal(kv.store.size, 0);
    const good = await handlePromptSubmit(promptBody({ website: "https://example.com/" }), kv);
    assert.equal(good.status, 200);
    const record = JSON.parse([...kv.store.values()][0].value);
    assert.equal(record.website, "https://example.com/");
  });

  test("tool submission without website is NOT handled here, so the tool path still rejects it", async () => {
    const kv = fakeKv();
    // The prompt branch must not accept or rewrite a tool submission; the
    // existing tool validation in handleSubmit still sees it and rejects
    // the empty website, exactly as before.
    const result = await handlePromptSubmit(toolBody(), kv);
    assert.equal(result.handled, false);
    assert.equal(kv.store.size, 0);
    assert.equal(isPromptSubmission(toolBody()), false);
  });

  test("update path unchanged: update submissions fall through", async () => {
    const kv = fakeKv();
    const result = await handlePromptSubmit(toolBody({ type: "update", tool: "some-tool", website: "https://example.com/" }), kv);
    assert.equal(result.handled, false);
    assert.equal(kv.store.size, 0);
  });

  test("a valid prompt never reaches the inner handler; a tool submission does, unchanged", async () => {
    const kv = fakeKv();
    const seen = [];
    const inner = {
      async fetch(request) {
        seen.push(await request.clone().json());
        return Response.json({ ok: true });
      },
    };
    // Simulate what handleSubmit does with the module: prompt first, else inner.
    async function submit(body) {
      const prompt = await handlePromptSubmit(body, kv);
      if (prompt.handled) return new Response(JSON.stringify(prompt.body), { status: prompt.status });
      return inner.fetch(new Request("https://api.agentscouthq.com/submit", {
        method: "POST",
        body: JSON.stringify(body),
        headers: { "content-type": "application/json" },
      }));
    }
    const promptResponse = await submit(promptBody());
    assert.equal(promptResponse.status, 200);
    assert.equal(seen.length, 0);
    const toolResponse = await submit(toolBody({ website: "https://example.com/" }));
    assert.equal(toolResponse.status, 200);
    assert.equal(seen.length, 1);
    assert.equal(seen[0].type, "new");
    assert.equal(seen[0].website, "https://example.com/");
  });

  test("missing KV binding fails closed with 503, not as a tool listing", async () => {
    const result = await handlePromptSubmit(promptBody(), null);
    assert.equal(result.handled, true);
    assert.equal(result.status, 503);
  });

  test("a prompt stores a sanitized referrer and the email has one Referrer line", async () => {
    const kv = fakeKv();
    const sent = [];
    const long = "https://news.example/item?" + "q".repeat(400);
    const result = await handlePromptSubmit(promptBody({
      referrer: long,
      name: 'Title with <tag> & "quotes"',
    }), kv, 1795019000000, async (message) => { sent.push(message); });
    assert.equal(result.status, 200);
    const record = JSON.parse([...kv.store.values()][0].value);
    assert.equal(record.referrer.length, 300);
    assert.equal(record.referrer.startsWith("https://news.example/item?"), true);
    assert.equal(sent.length, 1);
    const lines = sent[0].text.split("\n").filter((line) => line.startsWith("Referrer:"));
    assert.deepEqual(lines, [`Referrer: ${record.referrer}`]);
    assert.ok(sent[0].html.includes("Referrer"));
    assert.ok(!sent[0].html.includes("<tag>"));
  });

  test("an invalid or own-host referrer is stored empty and does not reject the prompt", async () => {
    const kv = fakeKv();
    const sent = [];
    const result = await handlePromptSubmit(promptBody({
      referrer: "https://user:secret@www.agentscouthq.com/submit.html",
    }), kv, Date.now(), async (message) => { sent.push(message); });
    assert.equal(result.status, 200);
    const record = JSON.parse([...kv.store.values()][0].value);
    assert.equal(record.referrer, "");
    assert.match(sent[0].text, /^Referrer: $/m);
    assert.equal(sent[0].text.includes("secret"), false);
  });

  test("validatePromptSubmission rejects a non-object body", () => {
    assert.equal(validatePromptSubmission(null).ok, false);
    assert.equal(validatePromptSubmission("prompt").ok, false);
  });
});
