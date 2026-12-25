# agentscout-bot-delivery (TASK-34/70)

Stripe `checkout.session.completed` webhook -> ZIP delivery order.
Buy buttons tag checkouts with `?client_reference_id=<slug>` (5-pack: slugs
joined with `_`; all-25: `all25`; flagships: ops-monitor / seo-aeo /
market-intel / ceo-coordinator / bundle-4). The Worker verifies the Stripe
signature (5-min replay tolerance), dedupes on event id via KV, maps the
reference to ZIP URL(s), and POSTs the order HMAC-signed to
`DELIVERY_WEBHOOK_URL` so support@ emails the buyer.

TASK-70/72: buyer links are HMAC-SHA256 signed, expiring (default 7 days,
`DOWNLOAD_TTL_SECONDS`) `GET /download/:slug?exp=&sig=` URLs streamed from the
private R2 bucket bound as `BOT_ZIPS_BUCKET` (`agentscout-bot-zips`, flat keys:
`<role>.zip` / flagship basename). Invalid token 401, expired 403, unknown
slug/missing object 404. Phase 2 removed the public ZIPs; private R2 is the
sole delivery source, and without `DOWNLOAD_SIGNING_SECRET` orders are
flagged `needs_manual` (no public fallback).

Deploy (Grok): create private R2 bucket `agentscout-bot-zips` (no public
access), run `scripts/upload_bot_zips_to_r2.sh` (30 ZIPs, idempotent), set
secret `DOWNLOAD_SIGNING_SECRET`, custom domain delivery.agentscouthq.com,
KV `DELIVERY_KV`, secrets `STRIPE_WEBHOOK_SECRET`, `DELIVERY_WEBHOOK_URL`,
`DELIVERY_WEBHOOK_SECRET`. Stripe Dashboard webhook endpoint:
https://delivery.agentscouthq.com/stripe-webhook — Test Mode first.
Public ZIPs were removed in Phase 2 (TASK-72) after signed R2 delivery
was verified live.
Tests: `node --test test/worker.test.mjs`
