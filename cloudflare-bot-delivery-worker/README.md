# agentscout-bot-delivery (TASK-34)

Stripe `checkout.session.completed` webhook -> ZIP delivery order.
Buy buttons tag checkouts with `?client_reference_id=<slug>` (5-pack: slugs
joined with `_`; all-25: `all25`; flagships: ops-monitor / seo-aeo /
market-intel / ceo-coordinator / bundle-4). The Worker verifies the Stripe
signature (5-min replay tolerance), dedupes on event id via KV, maps the
reference to ZIP URL(s), and POSTs the order HMAC-signed to
`DELIVERY_WEBHOOK_URL` so support@ emails the buyer.

Deploy (Grok): custom domain delivery.agentscouthq.com, KV `DELIVERY_KV`,
secrets `STRIPE_WEBHOOK_SECRET`, `DELIVERY_WEBHOOK_URL`,
`DELIVERY_WEBHOOK_SECRET`. Stripe Dashboard webhook endpoint:
https://delivery.agentscouthq.com/stripe-webhook — Test Mode first.
Public ZIPs stay until signed delivery is verified live and owner approves removal.
Tests: `node --test test/worker.test.mjs`
