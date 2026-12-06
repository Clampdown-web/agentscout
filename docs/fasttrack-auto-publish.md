# Fast-Track auto-publish (draft, TASK-25)

Owner decisions, Dec 5, 2026 (via Grok, voice 2:15 PM PT; confirmed
2:16 PM): build Fast-Track auto-publish as a draft. When a customer pays
for Fast-Track, the listing goes live automatically in the next morning
build with no per-listing owner approval. Add-on (2:17 PM): also
trigger on the Stripe payment-succeeded event, so a paid Fast-Track
goes live right away; the morning build stays as a fallback sweep.
Refund line is "not listed within 2 days of payment" everywhere (the
2-day call supersedes the 1-day call and the 24-hours question). Free
listing wait stays a 10-day review. Draft only: nothing pushed, merged, or
deployed.

## The three features

1. **Auto-publish in the next morning build after payment**, with the
   SAME validation free listings pass before going live (logo gate,
   link check, thin-page rule, whatever the free batch runs; reuse
   those functions, don't fork them). A failure holds the listing and
   flags the owner.
2. **Owner notice each time a Fast-Track publishes**: tool name, live
   page link, paid time, live time.
3. **Owner hold flag that pauses auto-publish**, global plus
   per-listing, checked by the build before publishing.

## What is in this draft PR

- `cloudflare-image-worker-patches/fasttrack-webhook.js` (+
  `fasttrack-webhook.test.mjs`, 18 tests, all passing) — drop-in for
  the agentscout-image worker (`api.agentscouthq.com`), same pattern
  as `prompt-submit.js`. Verifies the Stripe signature (HMAC-SHA256,
  5-min tolerance, constant-time compare), accepts only
  `checkout.session.completed`, marks the submission paid in the
  `/submit` KV (`sub:` keys: `paid`, `paidAt`,
  `publish_after = paidAt`, Stripe event id, amount), runs the
  Worker-side slice of validation (live-link check only — see below),
  honors the hold flag, triggers the deploy hook when it can, and
  notifies the owner by email. Idempotent: processed Stripe event ids
  are kept 7 days; redeliveries change nothing. Unmatched payments
  are recorded under `fasttrack:unmatched:<eventId>` and flagged, never
  dropped, never auto-published.
- `scripts/fasttrack_sweep.py` (+ `scripts/test_fasttrack_sweep.py`,
  22 checks, all passing) — the morning fallback sweep. Pure
  decide/publish/hold/skip logic over exported paid records, the
  cutover rule in one place (`publish_after_for`), and the published
  notice builder (tool name, live link, paid time, live time). The
  validator is injected: the module ships only the live-link slice and
  says so on every run. The full gate is the morning build's existing
  `verify()` call.
- `build_tasks.py` submit flow (§5) — after a Fast-Track submission
  is saved, the $15 Payment Link is opened with
  `?client_reference_id=<submission key>` appended, so Stripe
  returns the key on `checkout.session.completed` and the webhook
  can match the payment. Only the per-submission checkout link
  gets the parameter; the static Payment Link URLs in comparison
  tables, llms.txt/llms-full.txt lines, and api/products.json are
  unchanged (they cannot carry a per-submission key).
- This doc. The `render_maker_listed_email.py` recheck: no days
  wording anywhere in it (only a refunds-link line) — nothing to
  change there. (Grok's research note said to change a `days=5`
  default in it; that file is the Bot Store renderer and has no days
  parameter. The maker emails live outside this repo.)

## (1) Code that fits in this draft PR

- The webhook module + tests above, and the sweep + tests above.
- The hold flag as KV keys the build already has to read:
  `fasttrack:hold` = `"1"` (global), and `hold: true` on a submission
  record (per-listing). Both are checked by the webhook before any
  deploy-hook call and by the sweep before any publish.
- The refund line ("within 2 days of payment") is already in this PR
  in all 6 spots (build_tasks.py x4, build_sponsor.py, build_aeo.py).
- NOT in this PR, on purpose: any change to the submit worker's
  entry/router (the worker source is not in this repo), or to the
  morning build itself (it lives on Grok's computer). The submit
  PAGE change (build_tasks.py, §5) IS in this PR. Those are wiring
  steps, listed in (2).

## (2) Off-repo steps that need the owner or CEO Grok

- **Payment-to-submission identity (primary fix in this PR;
  live end-to-end check still off-repo).** The $15 Fast-Track
  flow is a static Stripe Payment Link
  (`buy.stripe.com/3cIaEY6T15hlfJr135e7m0e`). The submit page now
  appends `?client_reference_id=<submission key>` to that link
  after a Fast-Track submission is saved (build_tasks.py submit
  flow, §5): the key comes from the /submit response, and Stripe
  returns `client_reference_id` on `checkout.session.completed`,
  so the webhook matches each payment to its listing. This is the
  primary path — no Checkout Session needed. Two things still
  off-repo: (a) the /submit worker must include the submission key
  in its JSON response (its source is not in this repo; if it does
  not return a key today, the page falls back to the plain link
  and the payment lands unmatched, flagged, as before); (b) a live
  end-to-end check (real $15 payment through the link, webhook,
  and morning build) has not been run. Fallback, only if the
  URL-parameter approach does not work: replace the link with a
  Checkout Session created per submission, stamping
  `client_reference_id` or `metadata.submission_key` = the `sub:`
  key. Matching by payer email is NOT used (fragile: shared
  emails, the X Money path has no email at all).
- **Stripe webhook endpoint + secret.** Create the endpoint in the
  Stripe Dashboard (e.g. `POST https://api.agentscouthq.com/stripe-webhook`,
  event `checkout.session.completed`), store its signing secret on the
  agentscout-image Worker (`wrangler secret put STRIPE_WEBHOOK_SECRET`),
  deploy the Worker. Never print the secret.
- **Wire the route.** Add the `/stripe-webhook` route to the worker's
  entry file (not in this repo) calling `handleStripeWebhook`.
  One line at the router, same as the prompt-submit integration.
- **Owner notice channel ("chat").** Email to support@agentscouthq.com
  is the only owner channel that exists Worker-side, and it is what
  this draft uses. If "chat notification" means a Roma task-chat ping,
  an X DM, or a Telegram message, that integration does not exist yet
  and Grok/owner must name it; the Worker cannot post to Roma.
- **Deploy hook for instant publish.** A Pages build-hook URL +
  secret (or the equivalent trigger for however the site deploys),
  stored on the Worker as `DEPLOY_HOOK_URL`. Without it, "goes live
  right away" cannot happen; the morning batch is the only publisher.
- **Morning-build wiring.** The build must (a) read `fasttrack:hold`
  and per-record holds, (b) run the full validation by reusing
  `scripts/add_tools.py::verify()` (link + logo) and the build-time
  thin-page checks before writing the page, (c) send the published
  notice, (d) update `runbooks/morning-build.md` wording. The
  runbook, the queue (`maker-batch-queue.md`, `publish_after`), and
  the build all live on Grok's computer — Grok wires them, as agreed.
- **Grok's audit notes.** Grok is running a read-only audit of
  today's payment-to-live path and will post design notes in the
  TASK-25 chat. Fold them in when they arrive — in particular the
  exact validation functions the morning batch runs (logo gate,
  link check, thin-page rule by name), and the deploy mechanism
  (Pages Git integration vs. hook), which this draft had to leave
  as integration points.

## (3) What rebuilds and deploys the static site per payment

- **How an instant publish would actually deploy a page.** The site
  is static: a listing exists only after a build regenerates the
  catalog pages from `api/tools.json` and the result is deployed.
  The webhook cannot write a page by itself. "Instant" means: the
  webhook POSTs the deploy hook, the build runs (full validation
  first; a failure holds the listing and flags the owner instead of
  publishing), and the deploy puts the new page live. One paid
  Fast-Track = one full site build + deploy.
- **Cost.** A full rebuild per payment costs build time on every
  $15 sale, including sales that arrive minutes apart (each would
  queue its own build). That is the price of "right away". If
  payments cluster, builds should be debounced/coalesced by the
  deploy side, not by the webhook — the webhook only fires the hook.
- **Lite mode (90% credits): fall back to the morning batch.** When
  `FASTTRACK_LITE_MODE=1` the webhook still marks the payment paid
  and sets `publish_after = paidAt`, but skips the deploy-hook call
  entirely. The morning sweep then publishes the listing on the next
  morning build, after the same full validation. The 2-day refund
  window still holds: worst case the listing goes live the next
  morning, well inside 2 days of payment. No per-payment rebuild, no
  extra credits. The hold flag works the same in both modes.
- **What must wait for a manual ask once lite mode starts.** The
  deploy-hook call itself (it is the only per-payment cost); any
  per-payment rebuild/debounce work; and the "chat" notice
  integration if it needs a new service. The webhook code, the
  sweep, the hold flags, and the paid-marking all ship in this draft
  and work in both modes — they cost nothing per payment.

## Validation split, stated plainly

The owner spec says "the SAME validation free listings pass ... reuse
those functions, don't fork them." The free-listing validators are
Python (`add_tools.verify()`, logo/image parsing, build-time checks).
The Worker is JavaScript and cannot import them. So the split is:

- **Worker (this draft):** live-link check only (site fetches 200).
  A failure holds the listing at payment time.
- **Morning build (Grok's wiring):** the full gate — `verify()` for
  link + logo, plus the thin-page rule — before the page is written.
  A failure there holds the listing and flags the owner; the buyer is
  protected by the 2-day refund window.

Reimplementing the logo/thin-page checks in JS inside the Worker
would fork the functions the spec says to reuse. If Grok's audit
names a JS-side validation the worker already runs, this split gets
revised when those notes land.

## (4) Repo-side engine + hold switch + morning-build hook (Dec 5, ~2:30 PM PT)

The earlier draft had the webhook (instant path) and the sweep
(decide/publish/hold/skip over records), but no repo-side engine that
actually publishes into the catalog with the real free-listing
validation, no hold switch the owner can flip in the repo, and no hook
in the morning build. This pass adds all three. Draft only: nothing
pushed, merged, or deployed.

- `scripts/fasttrack_autopublish.py` (+
  `scripts/test_fasttrack_autopublish.py`, 21 checks, all passing) —
  the engine. `run_morning_sweep(catalog)` takes the in-memory catalog
  (tools.json as loaded by the build) and a list of paid Fast-Track
  records (`data/fasttrack-paid.json`, the KV `sub:` export), and for
  each record: skip if unpaid / not due / already published; hold if
  the global or per-listing hold is on; hold if a required field
  (name, website, category, pricing, audience, description) is
  missing; then run the default validator, which is
  `scripts/add_tools.py::verify()` on a row built from the record —
  the same function the free-listing import runs — and on success
  dedupe (`dedupe_check.keys`), takedown check
  (`takedown_blocklist.blocked`), logo save
  (`add_tools.save_logo` to `assets/logos/<slug>.png`), maker stamp
  (`maker_flag.stamp_new`: maker_submitted + submitted, Pacific
  date), copy-source stamp and new-listing gate
  (`guards/listing_quality_gate.stamp_copy_source` /
  `blocks_for_new_listing`, with `fast_track: true` on the entry, so
  Fast-Track rows are not gate failures), then append the entry to the
  catalog, stamp the record `published_at` / `published_slug`, and
  build an owner notice. Repo helpers are imported lazily inside the
  functions that need them, so importing the engine touches no files
  and no network; a validator / helpers can be injected (the tests do).
  A validation failure holds the listing with the reason; a
  `verify()` AssertionError (bad category/pricing) is caught and
  becomes a hold reason, never a crash. Idempotent: re-running the
  sweep skips already-published records (published_at stamp) and
  skips records whose slug is already in the catalog — a listing is
  never published twice.
- `data/fasttrack-autopublish.json` — the hold switch. One flag:
  `"hold"`. `true` = auto-publish paused, `false` = live. Shipped
  default is `true` (paused-safe); a missing or unreadable file also
  means hold. Flip procedure: edit the file, set `"hold"` to `false`
  to enable or `true` to pause, and update `hold_reason` /
  `updated`. The morning build reads it on every run; no redeploy of
  the config is needed. The Worker-side instant path has its own
  flag, KV key `fasttrack:hold` — flip both to fully enable or pause
  auto-publish.
- `build_site.py` (hook only; the rest of the file is remote main) —
  the morning-build fallback is now wired, not just documented. After
  the takedown filter and before the logo gate
  (`build_logocheck.run(t)`), the build calls
  `fasttrack_autopublish.run_morning_sweep(t)`. A newly published
  entry then gets its slug/use-cases, its tools.json write, and its
  tool page from the same build. The hook is a no-op when
  `data/fasttrack-paid.json` is absent, and it never fails the build:
  the call is wrapped in try/except and a sweep error only prints a
  warning. The logo file is saved by the engine before the logo gate
  runs, so a published entry passes it.
- Owner notice records: every publish appends one JSON record to
  `data/fasttrack-notices.json` (kind, tool, slug, live page link,
  paid time, live time, submission key, plus the email shape from
  `fasttrack_sweep.build_publish_notice` for the existing notice path
  to pick up). No chat API is invented here.

### Ship / wait split (Grok's ask, restated with the new pieces)

- **Ships in this draft:** the webhook module + tests, the sweep +
  tests, the engine + tests, the hold-switch config file, the
  `build_site.py` hook, the hold flags (KV `fasttrack:hold` +
  per-record hold), paid-marking, the refund 2-day lines.
- **Must wait for a manual ask once lite mode starts at 90%
  credits:** the deploy-hook call itself (the only per-payment
  cost); any per-payment rebuild/debounce work; and the "chat"
  notice integration if it needs a new service. (Lite mode itself
  is as Grok stated it: once lite mode starts at 90% credits, the
  webhook skips the deploy hook and the morning batch publishes
  instead — see §3.)
- **Still needs the owner or CEO Grok (off-repo):** the paid-records
  export — the morning build reads `data/fasttrack-paid.json`, which
  does not exist yet; somebody (Grok's side, where the queue and the
  build live) must export the KV `sub:` records to that file before
  each build, or the sweep stays a no-op. Everything else in §2
  stands: payment-to-submission identity, the Stripe webhook endpoint
  + secret, the `/stripe-webhook` route, the deploy hook, the owner
  "chat" notice channel.

### Open owner decisions (verbatim, undecided — do NOT decide them here)

- standing exception
- same-day copy
- held-listing policy
- listed email

Refund wording, canonical: every refund spot now reads "if not
listed within 2 days of payment" (build_tasks.py refunds page short
version, $15 section, EU/UK paragraph, FAQ answer;
build_sponsor.py REFUND_LINE; build_aeo.py llms-full line) — all 6
spots verified by grep, Dec 5 follow-up round. The EU/UK paragraph
was rewritten to the exact phrase in that round (it previously said
"miss the 2-day window").

## (5) Payment-to-submission identity: client_reference_id on the Payment Link (Dec 5 follow-up round, owner instruction: try the simpler fix first)

The problem: the $15 Fast-Track flow is a static Stripe Payment Link
with no submission reference, so the webhook could not tell which
submission paid. The owner asked for the simpler fix first: put the
submission key on the existing Payment Link as a URL parameter,
instead of building Checkout Sessions.

- **Where the parameter is appended (in this PR):** the submit-page
  success handler in `build_tasks.py`. After `/submit` saves the
  submission and returns its JSON, if the selected package is
  `fast_29` and the response carries a key, the handler opens the
  $15 Payment Link as
  `https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e?client_reference_id=<key>`
  — the same URL is set on the `sdone-pay-btn` button and passed to
  `window.open`. Stripe returns `client_reference_id` on
  `checkout.session.completed`, and the webhook
  (`parseFastTrackEvent`) reads it first, `metadata.submission_key`
  second, then matches the payment to the `sub:` KV record. The
  webhook accepts the full `sub:xxx` key or a bare id
  (`submissionKvKey` adds the `sub:` prefix).
- **Where the key comes from:** the `/submit` JSON response
  (`postSub` returns `j`; the handler reads `j.key ||
  j.submission_key || j.submissionKey || j.id`). The `/submit`
  worker source is not in this repo, so the exact field name could
  not be verified here — the read is defensive across the four
  likely names. If the worker does not return a key today, it must
  be changed to include it (off-repo, Grok's side). Until then the
  page falls back to the plain link and the payment lands unmatched
  and flagged, exactly as before.
- **Scope:** only the per-submission checkout link gets the
  parameter. The static Payment Link URLs are unchanged — comparison
  tables (`build_ci.py`), llms.txt / llms-full.txt lines
  (`build_extras.py`, `build_aeo.py`), api/products.json
  (`build_openapi.py`), `build_seo_new.py`, and the package JSON-LD
  in `build_tasks.py` cannot carry a per-submission key.
- **Fallback, only if the URL-parameter approach does not work:**
  Checkout Sessions created per submission, stamping
  `client_reference_id` or `metadata.submission_key` = the `sub:`
  key. The webhook already supports both; nothing in the webhook
  would need to change.
- **Tests:** 18 webhook tests (15 original + 3 new in this round:
  `client_reference_id` wins over `metadata.submission_key` when
  both are set; a bare-id `client_reference_id` matches the `sub:`
  KV record, marks paid, and triggers the deploy hook; a
  `client_reference_id` with no KV record is matched and recorded
  but does not deploy). The submit-page JS change is covered by
  `node --check` on the extracted submit script and by the submit
  widget tests (§10).
- **Still off-repo:** a live end-to-end check (real $15 payment
  through the link, webhook, and morning build) has not been run.

## (6) Audit rework + record dependencies (Dec 5, ~3:00 PM PT)

CEO Grok's read-only audit of origin/main `79f839a0fd3` reworked the
repo-side publish path. The webhook handler itself is NOT in this PR
any more — it lives in `~/workspace/agentscout-task25/deferred/`
(18 tests, passing) until the owner reviews the Worker design; this
PR carries a stub `cloudflare-stripe-worker/README.md` instead. What
ships here:

- `scripts/fast_track_publish.py` — per-payment publish. Runs
  `fast_track_precheck` (new in `scripts/guards/listing_quality_gate.py`:
  the same validation free listings get — new-listing minimum,
  enrichment, logo, link, takedown, decision guard, $15/livemode/
  payment-id), then appends the tools.json row, the tool_rich.json
  entry, and runs `scripts/feature_tool.py add --reason=paid
  --expires=+7d`. On hold or failure it exits non-zero and writes
  nothing for that record.
- `scripts/fasttrack_hold.py` + `data/fast_track_hold.json` — the
  hold switch (`"paused": true` by default; per-record holds by
  payment id, submission key, or slug). `pr_check.py` gains a
  Fast-Track hold rule: a PR adding a Fast-Track row while paused or
  held fails. `build_site.py` runs the morning sweep
  (`scripts/fasttrack_autopublish.py`) inside the build, never
  failing the build on auto-publish. `scripts/morning_pipeline.py`
  lists the two new test files.
- **Record dependency (worker side, Grok to confirm):** a paid
  record must carry `pricing_checked` (a date, e.g. `2026-12-05`)
  stamped by the submit worker when it verifies pricing at submit
  time — the gate requires a pricing check date, so a record without
  one holds for the morning enrichment instead of publishing. Same
  class of dependency as the `/submit` submission key (§5). A record
  also needs 4+ tool-specific sentences across its features/who/long
  (the gate's enrichment minimum); thinner records hold for the
  morning enrichment. Holding is the designed behavior, not an
  error: held records are reported, never published unchecked.
- **Tests (all local, verified Dec 5 ~3:00 PM PT):**
  `test_fast_track_publish.py` 28/28, sweep 22/22, engine 21/21,
  submit widget 4/4, py_compile clean. Two fixes made while
  verifying: `publish_one` now carries `pricing_checked` from the
  record into the precheck tool dict (it was dropped, so every
  record failed the pricing-date check), and the slug is derived
  before the hold check (a slug on the hold list was never matched,
  because the check ran first).
