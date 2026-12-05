# cloudflare-stripe-worker (stub, TASK-25 draft)

The Stripe webhook for Fast-Track auto-publish lives here eventually.
This is a stub only: **nothing in this folder is deployed, and no
Worker is created by this PR.** The Worker, the Stripe webhook
endpoint, and the routine wording wait for the owner (CEO Grok's
audit, Dec 5, 2026).

## What the Worker will do

- Listen for `checkout.session.completed` (a $15 Fast-Track payment
  went through) plus refund/dispute events.
- Verify the Stripe signature on every request before doing anything.
- Match the payment to its submission by `client_reference_id` on
  the checkout session (the submit page appends
  `?client_reference_id=<submission key>` to the $15 Payment Link;
  see `docs/fasttrack-auto-publish.md` §5). A payment with no
  matching `sub:` record is recorded and held, never published.
- Mark the matching record paid (`publish_after = paidAt`) and, when
  the instant path is enabled, trigger the deploy hook so the listing
  goes live right away. The morning build stays as the fallback sweep
  (`scripts/fasttrack_autopublish.py`).
- Respect the hold flags: the KV key `fasttrack:hold` (global) and
  the per-record hold. A held payment publishes nothing.

## Secret

- Signing secret name: `STRIPE_WEBHOOK_SECRET`. The name only: never
  put a secret value in this repo, in a doc, or in a chat message.
  The secret is created in the Stripe dashboard and stored on the
  Worker by the owner or CEO Grok (off-repo).

## Status

- A full draft handler with tests was written for the earlier
  auto-publish draft and is kept in the workspace outside this PR
  (`~/workspace/agentscout-task25/deferred/fasttrack-webhook.js`,
  18 tests) until the owner reviews the Worker design. It is not
  part of this PR.
- The repo-side publish path is `scripts/fast_track_publish.py`
  (per-payment) and `scripts/fasttrack_autopublish.py` (morning
  sweep); both run the same validation free listings get and both
  read the hold switch in `data/fast_track_hold.json`.
