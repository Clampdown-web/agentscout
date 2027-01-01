var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// src/cap.js
var AskScoutCap = class {
  static {
    __name(this, "AskScoutCap");
  }
  constructor(ctx) {
    this.ctx = ctx;
    this.sql = ctx.storage.sql;
    this.sql.exec(
      "CREATE TABLE IF NOT EXISTS caps (k TEXT PRIMARY KEY, n INTEGER NOT NULL)"
    );
  }
  count(key) {
    const row = this.sql.exec("SELECT n FROM caps WHERE k = ?", key).toArray()[0];
    return row ? Number(row.n) || 0 : 0;
  }
  bump(key) {
    this.sql.exec(
      "INSERT INTO caps (k, n) VALUES (?, 1) ON CONFLICT(k) DO UPDATE SET n = n + 1",
      key
    );
    return this.count(key);
  }
  async fetch(request) {
    const body = await request.json();
    const day = String(body.day || "");
    const ip = String(body.ip || "unknown");
    const siteKey = `site:${day}`;
    const ipKey = `ip:${day}:${ip}`;
    if (body.action === "reserve") {
      if (this.count(siteKey) >= Number(body.siteLimit || 550)) {
        return Response.json({ ok: false, reason: "cap-reached" });
      }
      if (this.count(ipKey) >= Number(body.ipLimit || 30)) {
        return Response.json({ ok: false, reason: "rate-limited" });
      }
      this.bump(siteKey);
      this.bump(ipKey);
      return Response.json({ ok: true, site: this.count(siteKey), ip: this.count(ipKey) });
    }
    if (body.action === "refund") {
      for (const key of [siteKey, ipKey]) {
        const n = this.count(key);
        if (n > 0) this.sql.exec("UPDATE caps SET n = ? WHERE k = ?", n - 1, key);
      }
      return Response.json({ ok: true });
    }
    return Response.json({ ok: false, reason: "bad-action" }, { status: 400 });
  }
};

// src/logic.js
var MODEL = "@cf/ibm-granite/granite-4.0-h-micro";
var DAILY_CAP = 550;
var MAX_QUESTION = 200;
var MAX_CANDIDATES = 30;
var MAX_REASON = 90;
var ALLOWED_HOSTS = /* @__PURE__ */ new Set([
  "agentscouthq.com",
  "www.agentscouthq.com",
  "localhost",
  "127.0.0.1"
]);
function utcDay(now = /* @__PURE__ */ new Date()) {
  return now.toISOString().slice(0, 10);
}
__name(utcDay, "utcDay");
function normalizeQuestion(question) {
  return String(question || "").toLowerCase().replace(/\s+/g, " ").trim().slice(0, MAX_QUESTION);
}
__name(normalizeQuestion, "normalizeQuestion");
function hostAllowed(value) {
  if (!value) return false;
  try {
    const host = new URL(value).hostname.toLowerCase();
    return ALLOWED_HOSTS.has(host);
  } catch {
    return false;
  }
}
__name(hostAllowed, "hostAllowed");
function originAllowed(request) {
  const origin = request.headers.get("Origin");
  const referer = request.headers.get("Referer");
  if (origin) return hostAllowed(origin);
  if (referer) return hostAllowed(referer);
  return false;
}
__name(originAllowed, "originAllowed");
function cleanCandidate(raw) {
  if (!raw || typeof raw !== "object") return null;
  const slug = String(raw.slug || "").trim().toLowerCase();
  const name = String(raw.name || "").trim();
  if (!/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug) || !name) return null;
  const useCases = Array.isArray(raw.use_cases) ? raw.use_cases.map((item) => String(item || "").trim()).filter(Boolean).slice(0, 8) : [];
  return {
    slug,
    name: name.slice(0, 120),
    category: String(raw.category || "").trim().slice(0, 80),
    description: String(raw.description || "").trim().slice(0, 240),
    use_cases: useCases
  };
}
__name(cleanCandidate, "cleanCandidate");
function parseBody(body) {
  const question = normalizeQuestion(body && body.question);
  if (!question) return { error: "empty-question" };
  if (String(body && body.question || "").length > MAX_QUESTION) return { error: "question-too-long" };
  const incoming = Array.isArray(body && body.candidates) ? body.candidates : [];
  if (!incoming.length) return { error: "no-candidates" };
  if (incoming.length > MAX_CANDIDATES) return { error: "too-many-candidates" };
  const seen = /* @__PURE__ */ new Set();
  const candidates = [];
  for (const raw of incoming) {
    const row = cleanCandidate(raw);
    if (!row || seen.has(row.slug)) continue;
    seen.add(row.slug);
    candidates.push(row);
  }
  if (candidates.length < 4) return { error: "no-candidates" };
  return { question, candidates };
}
__name(parseBody, "parseBody");
function cacheKey(question, candidates) {
  const slugs = candidates.map((row) => row.slug).slice().sort().join(",");
  return `https://ask-scout.cache/${encodeURIComponent(question)}/${encodeURIComponent(slugs)}`;
}
__name(cacheKey, "cacheKey");
function buildPrompt(question, candidates) {
  const lines = candidates.map((row, index) => {
    const uses = row.use_cases.length ? ` Uses: ${row.use_cases.join(", ")}.` : "";
    return `${index + 1}. slug=${row.slug} | ${row.name} | ${row.category} | ${row.description}${uses}`;
  });
  return [
    "Pick the 4 best tools for the question.",
    "Use ONLY the candidates below. Do not invent tools or slugs.",
    "For each pick write one plain reason, at most 90 characters.",
    "The reason must stay within that candidate's description or use cases. No hype.",
    'Reply with JSON only: {"picks":[{"slug":"...","reason":"..."}]}',
    `Question: ${question}`,
    "Candidates:",
    ...lines
  ].join("\n");
}
__name(buildPrompt, "buildPrompt");
function extractJson(text) {
  const raw = String(text || "");
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start < 0 || end <= start) return null;
  try {
    return JSON.parse(raw.slice(start, end + 1));
  } catch {
    return null;
  }
}
__name(extractJson, "extractJson");
function reasonOk(reason, candidate) {
  const text = String(reason || "").replace(/\s+/g, " ").trim();
  if (!text || text.length > MAX_REASON) return "";
  const hay = `${candidate.description} ${candidate.use_cases.join(" ")} ${candidate.category} ${candidate.name}`.toLowerCase();
  const words = text.toLowerCase().split(/[^a-z0-9+]+/).filter((word) => word.length > 3);
  const grounded = words.filter((word) => hay.includes(word)).length;
  if (words.length && grounded === 0) return "";
  return text;
}
__name(reasonOk, "reasonOk");
function validatePicks(modelText2, candidates) {
  const parsed = extractJson(modelText2);
  const rows = parsed && Array.isArray(parsed.picks) ? parsed.picks : [];
  const bySlug = new Map(candidates.map((row) => [row.slug, row]));
  const picks = [];
  const seen = /* @__PURE__ */ new Set();
  for (const row of rows) {
    const slug = String(row && row.slug || "").trim().toLowerCase();
    const candidate = bySlug.get(slug);
    if (!candidate || seen.has(slug)) continue;
    const reason = reasonOk(row && row.reason, candidate);
    if (!reason) continue;
    seen.add(slug);
    picks.push({
      slug: candidate.slug,
      name: candidate.name,
      reason,
      url: `/tools/${candidate.slug}.html`
    });
    if (picks.length === 4) break;
  }
  return picks.length === 4 ? picks : null;
}
__name(validatePicks, "validatePicks");
function modelText(result) {
  if (!result) return "";
  if (typeof result === "string") return result;
  if (typeof result.response === "string") return result.response;
  if (result.result && typeof result.result.response === "string") return result.result.response;
  return "";
}
__name(modelText, "modelText");

// src/worker.js
var IP_DAY_CAP = 30;
function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store"
    }
  });
}
__name(json, "json");
async function capCall(env, payload) {
  const id = env.ASK_CAP.idFromName("utc-day");
  const stub = env.ASK_CAP.get(id);
  const res = await stub.fetch("https://ask-scout-cap/cap", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload)
  });
  return res.json();
}
__name(capCall, "capCall");
var worker_default = {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204 });
    }
    if (request.method !== "POST" || !url.pathname.startsWith("/api/ask-scout")) {
      return json({ error: "not-found" }, 404);
    }
    if (!originAllowed(request)) {
      return json({ error: "forbidden" }, 403);
    }
    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: "bad-json" }, 400);
    }
    const parsed = parseBody(body);
    if (parsed.error) return json({ error: parsed.error }, 400);
    const ip = request.headers.get("CF-Connecting-IP") || "local";
    if (env.ASK_RL_MIN) {
      const minute = await env.ASK_RL_MIN.limit({ key: ip });
      if (!minute.success) return json({ error: "rate-limited" }, 429);
    }
    const key = cacheKey(parsed.question, parsed.candidates);
    const cache = caches.default;
    const cached = await cache.match(key);
    if (cached) return cached;
    const day = utcDay();
    if (env.ASK_CAP) {
      const reserved = await capCall(env, {
        action: "reserve",
        day,
        ip,
        siteLimit: DAILY_CAP,
        ipLimit: IP_DAY_CAP
      });
      if (!reserved.ok) {
        return json({ error: reserved.reason || "cap-reached" }, 429);
      }
    }
    try {
      const result = await env.AI.run(MODEL, {
        messages: [
          { role: "system", content: "You rank directory listings and reply with JSON only." },
          { role: "user", content: buildPrompt(parsed.question, parsed.candidates) }
        ],
        max_tokens: 280,
        temperature: 0.1
      });
      const picks = validatePicks(modelText(result), parsed.candidates);
      if (!picks) {
        if (env.ASK_CAP) await capCall(env, { action: "refund", day, ip });
        return json({ error: "invalid-ai" }, 502);
      }
      const payload = { picks, source: "ai" };
      const response = json(payload);
      const cachedResponse = new Response(response.body, response);
      cachedResponse.headers.set("cache-control", "public, max-age=86400");
      ctx.waitUntil(cache.put(key, cachedResponse.clone()));
      return cachedResponse;
    } catch (err) {
      if (env.ASK_CAP) await capCall(env, { action: "refund", day, ip });
      return json({ error: "ai-failed" }, 502);
    }
  }
};

// ../../../../../home/ubuntu/.npm/_npx/6e2db7aee0857794/node_modules/wrangler/templates/middleware/middleware-ensure-req-body-drained.ts
var drainBody = /* @__PURE__ */ __name(async (request, env, _ctx, middlewareCtx) => {
  try {
    return await middlewareCtx.next(request, env);
  } finally {
    try {
      if (request.body !== null && !request.bodyUsed) {
        const reader = request.body.getReader();
        while (!(await reader.read()).done) {
        }
      }
    } catch (e) {
      console.error("Failed to drain the unused request body.", e);
    }
  }
}, "drainBody");
var middleware_ensure_req_body_drained_default = drainBody;

// ../../../../../home/ubuntu/.npm/_npx/6e2db7aee0857794/node_modules/wrangler/templates/middleware/middleware-miniflare3-json-error.ts
function reduceError(e) {
  return {
    name: e?.name,
    message: e?.message ?? String(e),
    stack: e?.stack,
    cause: e?.cause === void 0 ? void 0 : reduceError(e.cause)
  };
}
__name(reduceError, "reduceError");
var jsonError = /* @__PURE__ */ __name(async (request, env, _ctx, middlewareCtx) => {
  try {
    return await middlewareCtx.next(request, env);
  } catch (e) {
    const error = reduceError(e);
    return Response.json(error, {
      status: 500,
      headers: { "MF-Experimental-Error-Stack": "true" }
    });
  }
}, "jsonError");
var middleware_miniflare3_json_error_default = jsonError;

// .wrangler/tmp/bundle-3AHazq/middleware-insertion-facade.js
var __INTERNAL_WRANGLER_MIDDLEWARE__ = [
  middleware_ensure_req_body_drained_default,
  middleware_miniflare3_json_error_default
];
var middleware_insertion_facade_default = worker_default;

// ../../../../../home/ubuntu/.npm/_npx/6e2db7aee0857794/node_modules/wrangler/templates/middleware/common.ts
var __facade_middleware__ = [];
function __facade_register__(...args) {
  __facade_middleware__.push(...args.flat());
}
__name(__facade_register__, "__facade_register__");
function __facade_invokeChain__(request, env, ctx, dispatch, middlewareChain) {
  const [head, ...tail] = middlewareChain;
  const middlewareCtx = {
    dispatch,
    next(newRequest, newEnv) {
      return __facade_invokeChain__(newRequest, newEnv, ctx, dispatch, tail);
    }
  };
  return head(request, env, ctx, middlewareCtx);
}
__name(__facade_invokeChain__, "__facade_invokeChain__");
function __facade_invoke__(request, env, ctx, dispatch, finalMiddleware) {
  return __facade_invokeChain__(request, env, ctx, dispatch, [
    ...__facade_middleware__,
    finalMiddleware
  ]);
}
__name(__facade_invoke__, "__facade_invoke__");

// .wrangler/tmp/bundle-3AHazq/middleware-loader.entry.ts
var __Facade_ScheduledController__ = class ___Facade_ScheduledController__ {
  constructor(scheduledTime, cron, noRetry) {
    this.scheduledTime = scheduledTime;
    this.cron = cron;
    this.#noRetry = noRetry;
  }
  static {
    __name(this, "__Facade_ScheduledController__");
  }
  #noRetry;
  noRetry() {
    if (!(this instanceof ___Facade_ScheduledController__)) {
      throw new TypeError("Illegal invocation");
    }
    this.#noRetry();
  }
};
function wrapExportedHandler(worker) {
  if (__INTERNAL_WRANGLER_MIDDLEWARE__ === void 0 || __INTERNAL_WRANGLER_MIDDLEWARE__.length === 0) {
    return worker;
  }
  for (const middleware of __INTERNAL_WRANGLER_MIDDLEWARE__) {
    __facade_register__(middleware);
  }
  const fetchDispatcher = /* @__PURE__ */ __name(function(request, env, ctx) {
    if (worker.fetch === void 0) {
      throw new Error("Handler does not export a fetch() function.");
    }
    return worker.fetch(request, env, ctx);
  }, "fetchDispatcher");
  return {
    ...worker,
    fetch(request, env, ctx) {
      const dispatcher = /* @__PURE__ */ __name(function(type, init) {
        if (type === "scheduled" && worker.scheduled !== void 0) {
          const controller = new __Facade_ScheduledController__(
            Date.now(),
            init.cron ?? "",
            () => {
            }
          );
          return worker.scheduled(controller, env, ctx);
        }
      }, "dispatcher");
      return __facade_invoke__(request, env, ctx, dispatcher, fetchDispatcher);
    }
  };
}
__name(wrapExportedHandler, "wrapExportedHandler");
function wrapWorkerEntrypoint(klass) {
  if (__INTERNAL_WRANGLER_MIDDLEWARE__ === void 0 || __INTERNAL_WRANGLER_MIDDLEWARE__.length === 0) {
    return klass;
  }
  for (const middleware of __INTERNAL_WRANGLER_MIDDLEWARE__) {
    __facade_register__(middleware);
  }
  return class extends klass {
    #fetchDispatcher = /* @__PURE__ */ __name((request, env, ctx) => {
      this.env = env;
      this.ctx = ctx;
      if (super.fetch === void 0) {
        throw new Error("Entrypoint class does not define a fetch() function.");
      }
      return super.fetch(request);
    }, "#fetchDispatcher");
    #dispatcher = /* @__PURE__ */ __name((type, init) => {
      if (type === "scheduled" && super.scheduled !== void 0) {
        const controller = new __Facade_ScheduledController__(
          Date.now(),
          init.cron ?? "",
          () => {
          }
        );
        return super.scheduled(controller);
      }
    }, "#dispatcher");
    fetch(request) {
      return __facade_invoke__(
        request,
        this.env,
        this.ctx,
        this.#dispatcher,
        this.#fetchDispatcher
      );
    }
  };
}
__name(wrapWorkerEntrypoint, "wrapWorkerEntrypoint");
var WRAPPED_ENTRY;
if (typeof middleware_insertion_facade_default === "object") {
  WRAPPED_ENTRY = wrapExportedHandler(middleware_insertion_facade_default);
} else if (typeof middleware_insertion_facade_default === "function") {
  WRAPPED_ENTRY = wrapWorkerEntrypoint(middleware_insertion_facade_default);
}
var middleware_loader_entry_default = WRAPPED_ENTRY;
export {
  AskScoutCap,
  __INTERNAL_WRANGLER_MIDDLEWARE__,
  middleware_loader_entry_default as default
};
//# sourceMappingURL=worker.js.map
