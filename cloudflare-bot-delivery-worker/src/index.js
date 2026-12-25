// TASK-34/70: Stripe bot-store delivery Worker (agentscout-bot-delivery).
// POST /stripe-webhook verifies Stripe-Signature, maps client_reference_id
// to product slug(s), and POSTs the verified paid order (HMAC-signed) to
// env.DELIVERY_WEBHOOK_URL so support@ emails the buyer signed, expiring
// GET /download/:slug links backed by the private R2 bucket BOT_ZIPS_BUCKET.
// Phase 1: public ZIPs stay up; if DOWNLOAD_SIGNING_SECRET is unset the
// webhook falls back to the public URLs so cutover cannot break buyers.
export const ROLES = ["accountant","appointment-setter","community-manager","content-strategist","copywriter","customer-support","data-analyst","email-marketer","google-review-replier","graphic-designer","influencer-scout","invoice-chaser","lead-gen","market-researcher","meta-ads-agent","outreach-agent","personal-assistant","product-builder","recruiter","seo-specialist","social-media-manager","tiktok-shop-manager","translator","video-editor","web-designer"];
const SITE = "https://agentscouthq.com";
export const FLAGSHIPS = {
  "ops-monitor": "/bot-packages/zips/agentscout-ops-monitor-bot.zip",
  "seo-aeo": "/bot-packages/zips/agentscout-seo-aeo-auditor-bot.zip",
  "market-intel": "/bot-packages/zips/agentscout-competitive-intel-bot.zip",
  "ceo-coordinator": "/bot-packages/zips/agentscout-ceo-coordinator-bot.zip",
  "bundle-4": "/bot-packages/zips/agentscout-4-bot-team-bundle.zip",
};
export const PLINKS = {tier1:"plink_1UVgsdKVzDFIUga8BkjhzuB0",tier5:"plink_1UVgt8KVzDFIUga8ZEhI5hgn",tier25:"plink_1UVgv8KVzDFIUga83wEaqIPN"};
const FLAGSHIP_CENTS = {"ops-monitor":3900,"seo-aeo":5900,"market-intel":5900,"ceo-coordinator":6900,"bundle-4":14900};
// R2 object keys (flat, unique): roles "<role>.zip", flagships their file
// basename. scripts/upload_bot_zips_to_r2.sh uploads with exactly these keys.
export const BOT_ZIP_KEYS = Object.fromEntries([
  ...ROLES.map(s => [s, `${s}.zip`]),
  ...Object.entries(FLAGSHIPS).map(([s, path]) => [s, path.split("/").pop()]),
]);
const DELIVERY = "https://delivery.agentscouthq.com";
export const DEFAULT_DOWNLOAD_TTL_SECONDS = 7 * 24 * 60 * 60;
// Amount/currency/link are verified so a $35 checkout cannot claim all25.
export function slugsForSession(session) {
  if (session.currency !== "usd") return null;
  const ref = session.client_reference_id || "", cents = session.amount_total, link = session.payment_link || null;
  const linkOk = expected => !link || link === expected;
  if (ref === "all25" || (!ref && link === PLINKS.tier25))
    return cents === 34900 && linkOk(PLINKS.tier25) ? [...ROLES] : null;
  if (FLAGSHIPS[ref]) return cents === FLAGSHIP_CENTS[ref] ? [ref] : null;
  const slugs = ref.split("_");
  if (!slugs.every(s => ROLES.includes(s)) || new Set(slugs).size !== slugs.length) return null;
  if (slugs.length === 1) return cents === 3500 && linkOk(PLINKS.tier1) ? slugs : null;
  if (slugs.length === 5) return cents === 11900 && linkOk(PLINKS.tier5) ? slugs : null;
  return null;
}
export function publicZipUrl(slug) {
  return FLAGSHIPS[slug] ? SITE + FLAGSHIPS[slug]
    : `${SITE}/bot-packages/25-agent-packs/zips/${slug}.zip`;
}
// Back-compat: public URLs for a session (Phase 1 fallback / existing tests).
export function zipsForSession(session) {
  const slugs = slugsForSession(session);
  return slugs ? slugs.map(publicZipUrl) : null;
}
function timingSafeEqual(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}
export async function signedDownloadUrl(slug, secret, nowSec, ttlSeconds = DEFAULT_DOWNLOAD_TTL_SECONDS) {
  const exp = nowSec + ttlSeconds;
  const sig = await hmacHex(secret, `${slug}.${exp}`);
  return `${DELIVERY}/download/${slug}?exp=${exp}&sig=${sig}`;
}
export async function verifyDownloadToken(slug, exp, sig, secret, nowSec) {
  if (!secret || !sig || !Number.isFinite(exp)) return "invalid";
  const expected = await hmacHex(secret, `${slug}.${exp}`);
  if (!timingSafeEqual(sig, expected)) return "invalid";
  if (exp <= nowSec) return "expired";
  return "ok";
}
async function handleDownload(url, env) {
  let slug;
  try { slug = decodeURIComponent(url.pathname.slice("/download/".length)); }
  catch { return new Response("not found", {status: 404}); }
  if (!slug || slug.includes("/") || !Object.hasOwn(BOT_ZIP_KEYS, slug))
    return new Response("not found", {status: 404});
  const rawExp = url.searchParams.get("exp") || "";
  if (!/^\d+$/.test(rawExp)) return new Response("invalid token", {status: 401});
  const exp = Number(rawExp);
  const verdict = await verifyDownloadToken(slug, exp, url.searchParams.get("sig"),
    env.DOWNLOAD_SIGNING_SECRET, Math.floor(Date.now() / 1000));
  if (verdict === "invalid") return new Response("invalid token", {status: 401});
  if (verdict === "expired") return new Response("link expired", {status: 403});
  if (!env.BOT_ZIPS_BUCKET) return new Response("downloads not configured", {status: 500});
  const obj = await env.BOT_ZIPS_BUCKET.get(BOT_ZIP_KEYS[slug]);
  if (!obj) return new Response("not found", {status: 404});
  const headers = new Headers({
    "Content-Type": "application/zip",
    "Content-Disposition": `attachment; filename="${BOT_ZIP_KEYS[slug]}"`,
    "Cache-Control": "private, no-store",
  });
  if (obj.size != null) headers.set("Content-Length", String(obj.size));
  return new Response(obj.body, {headers});
}

async function hmacHex(secret, data) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), {name:"HMAC",hash:"SHA-256"}, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(data));
  return [...new Uint8Array(sig)].map(b => b.toString(16).padStart(2,"0")).join("");
}
export async function verifyStripeSignature(payload, header, secret, nowSec, toleranceSec = 300) {
  if (!header || !secret) return false;
  let t = NaN; const v1s = [];
  for (const part of header.split(",")) { const i = part.indexOf("="); if (i < 0) continue;
    const k = part.slice(0,i).trim(), v = part.slice(i+1).trim();
    if (k === "t") t = Number(v); else if (k === "v1") v1s.push(v); }
  if (!t || Math.abs(nowSec - t) > toleranceSec) return false;
  const expected = await hmacHex(secret, `${t}.${payload}`);
  return v1s.some(given => { if (given.length !== expected.length) return false;
    let diff = 0; for (let i=0;i<given.length;i++) diff |= given.charCodeAt(i) ^ expected.charCodeAt(i);
    return diff === 0; });
}
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "GET" && url.pathname.startsWith("/download/")) return handleDownload(url, env);
    if (request.method !== "POST" || url.pathname !== "/stripe-webhook") return new Response("not found", {status:404});
    const payload = await request.text();
    const ok = await verifyStripeSignature(payload, request.headers.get("stripe-signature"), env.STRIPE_WEBHOOK_SECRET, Math.floor(Date.now()/1000));
    if (!ok) return new Response("bad signature", {status:400});
    let event; try { event = JSON.parse(payload); } catch { return new Response("bad json", {status:400}); }
    if (event.type !== "checkout.session.completed") return Response.json({ignored:event.type});
    const session = event.data.object;
    if (session.payment_status !== "paid") return Response.json({ignored:"unpaid"});
    if (env.DELIVERY_KV && await env.DELIVERY_KV.get(event.id)) return Response.json({duplicate:true});
    const ref = session.client_reference_id || "";
    const slugs = slugsForSession(session);
    let zips = null;
    if (slugs) {
      if (env.DOWNLOAD_SIGNING_SECRET) {
        const ttl = Number(env.DOWNLOAD_TTL_SECONDS) > 0
          ? Number(env.DOWNLOAD_TTL_SECONDS) : DEFAULT_DOWNLOAD_TTL_SECONDS;
        const now = Math.floor(Date.now() / 1000);
        zips = await Promise.all(slugs.map(s => signedDownloadUrl(s, env.DOWNLOAD_SIGNING_SECRET, now, ttl)));
      } else zips = slugs.map(publicZipUrl); // Phase 1 fallback until secret is set
    }
    const order = {
      event_id: event.id, livemode: !!event.livemode, client_reference_id: ref,
      email: session.customer_details?.email || session.customer_email || null,
      amount_total: session.amount_total, currency: session.currency,
      zips: zips || [], needs_manual: !zips,
    };
    if (!env.DELIVERY_WEBHOOK_URL) return new Response("delivery not configured", {status:500});
    {
      const body = JSON.stringify(order);
      const headers = {"content-type":"application/json"};
      if (env.DELIVERY_WEBHOOK_SECRET) headers["x-delivery-signature"] = await hmacHex(env.DELIVERY_WEBHOOK_SECRET, body);
      const res = await fetch(env.DELIVERY_WEBHOOK_URL, {method:"POST", headers, body});
      if (!res.ok) return new Response("delivery webhook failed", {status:502}); // Stripe retries; KV not marked
    }
    if (env.DELIVERY_KV) await env.DELIVERY_KV.put(event.id, "1", {expirationTtl: 60*60*24*30});
    return Response.json({delivered:true, needs_manual:order.needs_manual, zips:order.zips.length});
  }
};
