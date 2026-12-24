// TASK-34: Stripe bot-store delivery Worker (agentscout-bot-delivery).
// POST /stripe-webhook verifies Stripe-Signature, maps client_reference_id
// to ZIP URL(s), and POSTs the verified paid order (HMAC-signed) to
// env.DELIVERY_WEBHOOK_URL so support@ emails the buyer. No live deploy here.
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
// Amount/currency/link are verified so a $35 checkout cannot claim all25.
export function zipsForSession(session) {
  if (session.currency !== "usd") return null;
  const ref = session.client_reference_id || "", cents = session.amount_total, link = session.payment_link || null;
  const linkOk = expected => !link || link === expected;
  if (ref === "all25" || (!ref && link === PLINKS.tier25))
    return cents === 34900 && linkOk(PLINKS.tier25) ? ROLES.map(s => `${SITE}/bot-packages/25-agent-packs/zips/${s}.zip`) : null;
  if (FLAGSHIPS[ref]) return cents === FLAGSHIP_CENTS[ref] ? [SITE + FLAGSHIPS[ref]] : null;
  const slugs = ref.split("_");
  if (!slugs.every(s => ROLES.includes(s)) || new Set(slugs).size !== slugs.length) return null;
  if (slugs.length === 1) return cents === 3500 && linkOk(PLINKS.tier1) ? slugs.map(s => `${SITE}/bot-packages/25-agent-packs/zips/${s}.zip`) : null;
  if (slugs.length === 5) return cents === 11900 && linkOk(PLINKS.tier5) ? slugs.map(s => `${SITE}/bot-packages/25-agent-packs/zips/${s}.zip`) : null;
  return null;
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
    const zips = zipsForSession(session);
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
