import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const root = new URL("./", import.meta.url);

function sliceBetween(text, startMark, endMark) {
  const start = text.indexOf(startMark);
  const end = text.indexOf(endMark);
  assert.ok(start >= 0 && end > start, `${startMark} missing`);
  return text.slice(start, end + endMark.length);
}

function memoryStorage(seed) {
  const data = { ...(seed || {}) };
  return {
    getItem(key) { return Object.prototype.hasOwnProperty.call(data, key) ? data[key] : null; },
    setItem(key, value) { data[key] = String(value); },
    removeItem(key) { delete data[key]; },
    data,
  };
}

function loadCapture() {
  const app = readFileSync(new URL("./app.js", root), "utf8");
  const source = sliceBetween(app, "/* as-referrer:start */", "/* as-referrer:end */");
  const sandbox = { URL, Date, JSON, Math, String, isFinite };
  vm.createContext(sandbox);
  vm.runInContext(source, sandbox);
  return { cap: sandbox.ASReferrerCapture, sandbox };
}

function loadForm(opts = {}) {
  const html = readFileSync(new URL("./submit.html", root), "utf8");
  const source = sliceBetween(html, "/* as-ref-form:start */", "/* as-ref-form:end */");
  const hidden = { value: "" };
  const calls = [];
  const sandbox = {
    URL,
    String,
    location: { hostname: opts.host || "agentscouthq.com" },
    document: {
      referrer: opts.referrer || "",
      getElementById(id) { return id === "as-referrer" ? hidden : null; },
    },
    ASReferrer: opts.ASReferrer,
    gtag: opts.gtag,
    window: {
      ASConsent: opts.consent ? { get: () => opts.consent } : undefined,
    },
  };
  if (opts.disableGa) sandbox.window["ga-disable-G-TGDXK5F13D"] = true;
  if (opts.gtag) {
    sandbox.gtag = function () { calls.push([...arguments]); };
  }
  sandbox.window.gtag = sandbox.gtag;
  vm.createContext(sandbox);
  vm.runInContext(source, sandbox);
  return { sandbox, hidden, calls };
}

const NOW = 1_700_000_000_000;

function doc(referrer, path = "/tools/widget.html", host = "agentscouthq.com") {
  return { referrer, location: { hostname: host, pathname: path } };
}

test("first external referrer is stored for 30 days with only the landing path", () => {
  const { cap, sandbox } = loadCapture();
  const local = memoryStorage();
  sandbox.localStorage = local;
  sandbox.sessionStorage = memoryStorage();
  const saved = cap.remember(doc("https://news.example/item?id=9&utm=1", "/tools/widget.html?q=secret"), NOW);
  assert.equal(saved, "https://news.example/item?id=9&utm=1");
  const stored = JSON.parse(local.data[cap.KEY]);
  assert.deepEqual(Object.keys(stored).sort(), ["exp", "path", "url"]);
  assert.equal(stored.url, "https://news.example/item?id=9&utm=1");
  assert.equal(stored.path, "/tools/widget.html");
  assert.equal(stored.exp, NOW + cap.TTL);
  assert.equal(cap.TTL, 30 * 24 * 60 * 60 * 1000);
  const again = cap.remember(doc("https://other.example/later"), NOW + 1000);
  assert.equal(again, stored.url);
  assert.equal(JSON.parse(local.data[cap.KEY]).url, stored.url);
});

test("our host, a direct visit, and a non-http referrer are not stored", () => {
  const { cap, sandbox } = loadCapture();
  for (const referrer of [
    "",
    "https://agentscouthq.com/tools/other.html",
    "https://www.agentscouthq.com/",
    "https://api.agentscouthq.com/submit",
    "javascript:alert(1)",
  ]) {
    const local = memoryStorage();
    sandbox.localStorage = local;
    assert.equal(cap.remember(doc(referrer), NOW), "", referrer);
    assert.equal(local.data[cap.KEY], undefined);
  }
});

test("a stored referrer is used when the current page referrer is our own site", () => {
  const { cap, sandbox } = loadCapture();
  const local = memoryStorage();
  sandbox.localStorage = local;
  cap.remember(doc("https://news.example/from"), NOW);
  assert.equal(cap.current(doc("https://agentscouthq.com/best/"), NOW + 5), "https://news.example/from");
});

test("an expired referrer is replaced by the next external one", () => {
  const { cap, sandbox } = loadCapture();
  const local = memoryStorage();
  local.data[cap.KEY] = JSON.stringify({ url: "https://old.example/a", path: "/", exp: NOW });
  sandbox.localStorage = local;
  const saved = cap.remember(doc("https://new.example/b", "/submit.html"), NOW);
  assert.equal(saved, "https://new.example/b");
  assert.equal(JSON.parse(local.data[cap.KEY]).path, "/submit.html");
});

test("userinfo is dropped and the url is capped at 300 characters", () => {
  const { cap, sandbox } = loadCapture();
  const local = memoryStorage();
  sandbox.localStorage = local;
  const long = "https://user:secret@news.example/item?" + "q".repeat(400);
  const saved = cap.remember(doc(long), NOW);
  assert.equal(saved.includes("secret"), false);
  assert.equal(saved.startsWith("https://news.example/item?"), true);
  assert.equal(saved.length, 300);
});

test("sessionStorage is used only when localStorage throws", () => {
  const { cap, sandbox } = loadCapture();
  const session = memoryStorage();
  Object.defineProperty(sandbox, "localStorage", { get() { throw new Error("blocked"); } });
  sandbox.sessionStorage = session;
  const saved = cap.remember(doc("https://news.example/from"), NOW);
  assert.equal(saved, "https://news.example/from");
  assert.equal(JSON.parse(session.data[cap.KEY]).url, saved);
});

test("the submit form keeps the found dropdown and sends referrer only as a hidden field", () => {
  const tasks = readFileSync(new URL("./build_tasks.py", root), "utf8");
  const html = readFileSync(new URL("./submit.html", root), "utf8");
  const form = sliceBetween(html, "/* as-ref-form:start */", "/* as-ref-form:end */");
  const source = sliceBetween(tasks, "/* as-ref-form:start */", "/* as-ref-form:end */");
  assert.equal(form, source);
  assert.equal(html.includes('<input type="hidden" id="as-referrer" name="referrer" maxlength="300"'), true);
  assert.equal(html.includes('for="as-referrer"'), false);
  assert.equal(html.includes(">Referrer<"), false);
  const select = html.match(/<select id="found" name="found"[^>]*>.*?<\/select>/)[0];
  const values = [...select.matchAll(/<option value="([^"]*)"/g)].map((match) => match[1]);
  assert.deepEqual(values, [
    "",
    "X (Twitter)",
    "Google search",
    "Another AI directory",
    "AI assistant (Grok / ChatGPT / Claude / Perplexity)",
    "Newsletter",
    "Friend or colleague",
    "Reddit",
    "Product Hunt",
    "GitHub",
    "Other",
  ]);
  assert.equal(html.includes('id="foundother" name="foundother"'), true);
  assert.equal((html.match(/referrer:refUrl/g) || []).length, 2);
  assert.equal(html.includes("turnstileToken:ts"), true);
  assert.equal(html.includes("asGaSubmit(refUrl,fnd().a)"), true);
  assert.equal(tasks.includes('name="found"'), true);
});

test("submit falls back to document.referrer and skips our host", () => {
  const external = loadForm({ referrer: "https://news.example/land" });
  assert.equal(external.sandbox.asExtRef(), "https://news.example/land");
  assert.equal(external.hidden.value, "https://news.example/land");
  const internal = loadForm({ referrer: "https://agentscouthq.com/tools/x.html" });
  assert.equal(internal.sandbox.asExtRef(), "");
  const fromStore = loadForm({
    referrer: "https://www.agentscouthq.com/submit.html",
    ASReferrer() { return "https://news.example/first"; },
  });
  assert.equal(fromStore.sandbox.asExtRef(), "https://news.example/first");
});

test("gtag submit_tool runs only after a successful consent-allowed submit", () => {
  const allowed = {
    ready: true,
    decided: true,
    strict: false,
    analytics: true,
  };
  const ok = loadForm({
    gtag: true,
    consent: allowed,
  });
  const url = "https://news.example/" + "q".repeat(120);
  ok.sandbox.asGaSubmit(url, "Google search");
  assert.equal(ok.calls.length, 1);
  assert.equal(ok.calls[0][0], "event");
  assert.equal(ok.calls[0][1], "submit_tool");
  assert.equal(ok.calls[0][2].referrer_host, "news.example");
  assert.equal(ok.calls[0][2].referrer_url.length, 100);
  assert.equal(ok.calls[0][2].referrer_url, url.slice(0, 100));
  assert.equal(ok.calls[0][2].found, "Google search");

  const blocked = [
    loadForm({ consent: allowed }),
    loadForm({ gtag: true, disableGa: true, consent: allowed }),
    loadForm({ gtag: true, consent: { ready: true, decided: true, strict: false, analytics: false } }),
    loadForm({ gtag: true, consent: { ready: false, decided: false, strict: true, analytics: false } }),
    loadForm({ gtag: true, consent: { ready: true, decided: false, strict: true, analytics: false } }),
    loadForm({ gtag: true }),
  ];
  for (const form of blocked) {
    form.sandbox.asGaSubmit("https://news.example/x", "Reddit");
    assert.equal(form.calls.length, 0);
  }
});
