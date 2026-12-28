# Free listing wait: 30-day review — cutover rule (TASK-25)

This is the single source of truth for the cutover. Do not encode the rule
anywhere else.

## Current wait (Dec 28, 2026)

Free Community Listing wait is now a **30-day review**. Site copy, the email
renderer default, the API catalog, and `FREE_WAIT_DAYS_AFTER_CUTOVER` all say
30 days. Fast-Track stays $15 and same-day. Existing `publish_after` values
stay unchanged.

- **Received from Dec 28, 2026, 8:15 AM PT onward:** submitted + **30 days**.
- **Received before Dec 28, 2026, 8:15 AM PT:** keep the previously promised
  wait date.
- If `publish_after` is missing for a queued item, calculate it from the
  original submission time:
  - before the end of the Dec 5, 2026 morning batch (8:25 AM PT): + **5 days**;
  - from then until before Dec 28, 2026, 8:15 AM PT: + **10 days**;
  - from Dec 28, 2026, 8:15 AM PT onward: + **30 days**.

## Historical Dec 5, 2026 cutover

The Dec 5, 2026 notes below record the historical 5-day to 10-day cutover.
They do not apply to submissions received from Dec 28, 2026, 8:15 AM PT
onward. Use the current wait above.

### The change

- Free Community Listing wait: **5 days to a 10-day review**. Fast-Track stays $15
  and same-day.
- Effective tonight, Dec 5, 2026 (evening PT). The site copy, the email renderer
  default, and the API catalog all say '10-day review' from this change on.

### Cutover moment

- **Effective tonight, Dec 5, 2026 (evening PT)** — when the TASK-25 PR
  merges and the site rebuilds. Not Dec 8.
- The dividing line is the **Dec 5, 2026 morning batch (8:23-8:25 AM PT)**:
  any free submission that got the **5-day in-review email** in that batch
  keeps its **5-day** date. Every other free submission — received later
  today, tonight, in tomorrow morning's (Dec 6) maker review, and after —
  gets a **10-day** wait.

### Grandfathering (the queue)

- The wait is stored per listing as `publish_after` (submitted date + wait
  days). **Never rewrite an existing `publish_after` value.**
- The morning-batch items keep the 5-day `publish_after` from their
  Dec 5 in-review email. Do not touch them.
- Only new intakes received after the morning batch (Dec 5, 2026 08:25 AM
  PT) get submitted + 10 days.
- If `publish_after` is missing for a queued item: submitted date (`date_pt`)
  + 5 days if submitted before the morning batch, else + 10 days.
- Items already past their `publish_after` go out on the next morning build
  after release. No new 10-day wait is applied to them.

### Where the queue lives

- NOTE (Dec 5, 2026): `maker-batch-queue.md` — the file the TASK-25
  research cites for `publish_after` — does **not** exist in the
  `Clampdown-web/agentscout` repo, and no `publish_after` or due-date logic
  exists in the repo's builders or workers (verified by direct file checks
  and code search). The queue and the morning listing batch live outside
  this repo (submit worker KV / ops docs). The person operating the queue
  must apply this rule there; this document is the in-repo record of it.
  Resolved Dec 5: the queue, maker emails and account log are on CEO
  Grok's computer — Grok verifies them, nothing further for this PR.
  The email side already follows this same rule via the shared rule file
  `/workspace/notes/rules/free-listing-wait.md` (on the owner's machine).

## Files carrying the 30-day copy (in this repo)

- `build_tasks.py` — submit page copy, thank-you message, JSON-LD,
  homepage tier, about page.
- `build_sponsor.py` — package grid for the submit page and `api/metrics.json`.
  `sponsor.html` is not published; `_redirects` sends `/sponsor.html` to `/submit.html`.
- `build_seo_new.py` — homepage FAQ. `build_aeo.py` — `llms-full.txt`.
- `build_openapi.py` — `api/products.json` turnaround + deliverables.
- `build_ci.py` — comparison table. `build_extras.py` — `llms.txt`.
- `scripts/make_animated_infographics.py` — infographic text, for future
  regenerations (the rendered images are binaries, not in this PR).

## Left alone on purpose

- "$15 refund" line — **moved from a 5-day deadline to 2 days by owner (Dec 5, 2:15 PM PT call; supersedes the earlier 10-day and 1-day calls). Exact wording everywhere: "if not listed within 2 days of payment".** Changed in
  `build_tasks.py` refunds page (short version, $15 section, EU/UK
  paragraph, FAQPage JSON-LD), `build_sponsor.py` REFUND_LINE, and
  `build_aeo.py` (`llms-full.txt` refunds line). Separate from the free wait:
  the refund deadline is its own 2-day rule and is not grandfathered.
- "5-day boosts" competitor comparison (other directories charge $49 for
  5-day boosts) — describes competitors, not our wait.
- Tool pages' own pricing (for example Krotos Studio "5-day free trial") —
  the tool's own trial, not our listing wait.
