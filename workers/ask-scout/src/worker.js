import { AskScoutCap } from "./cap.js";
import {
  DAILY_CAP,
  MODEL,
  buildPrompt,
  cacheKey,
  modelText,
  originAllowed,
  parseBody,
  utcDay,
  validatePicks,
} from "./logic.js";

export { AskScoutCap };

const IP_DAY_CAP = 30;

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
    },
  });
}

async function capCall(env, payload) {
  const id = env.ASK_CAP.idFromName("utc-day");
  const stub = env.ASK_CAP.get(id);
  const res = await stub.fetch("https://ask-scout-cap/cap", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  return res.json();
}

export default {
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
        ipLimit: IP_DAY_CAP,
      });
      if (!reserved.ok) {
        return json({ error: reserved.reason || "cap-reached" }, 429);
      }
    }

    try {
      const result = await env.AI.run(MODEL, {
        messages: [
          { role: "system", content: "You rank directory listings and reply with JSON only." },
          { role: "user", content: buildPrompt(parsed.question, parsed.candidates) },
        ],
        max_tokens: 280,
        temperature: 0.1,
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
  },
};
