# Free listing wait: 5 days to 10 days — cutover rule (TASK-25)

This is the single source of truth for the cutover. Do not encode the rule
anywhere else.

## The change

- Free Community Listing wait: **5 days to 10 days**. Fast-Track stays $15
  and same-day.
- Effective at the cutover moment below. The site copy, the email renderer
  default, and the API catalog all say 10 days from this change on.

## Cutover moment

- **CUTOVER = the time this change goes live** (when the TASK-25 PR merges
  and the site rebuilds). The person merging records the exact timestamp
  here: **CUTOVER: _to be set at merge (expected Dec 5–6, 2026)_**.
- A submission's **received date** decides: received **before** the cutover
  keeps the **5-day** wait; received **on or after** the cutover gets the
  **10-day** wait.

## Grandfathering (the queue)

- The wait is stored per listing as `publish_after` (submitted date + wait
  days). **Never rewrite an existing `publish_after` value.**
- Only new intakes received on or after the cutover get submitted + 10 days.
- If `publish_after` is missing for a queued item: submitted date (`date_pt`)
  + 5 days if submitted before the cutover, else + 10 days.
- Items already past their `publish_after` go out on the next morning build
  after release. No new 10-day wait is applied to them.
- The **112 items queued at cutover (due Dec 6–10, 2026) keep their 5-day
  `publish_after` values**. Do not touch them.

## Where the queue lives

- NOTE (Dec 5, 2026): `maker-batch-queue.md` — the file the TASK-25
  research cites for `publish_after` — does **not** exist in the
  `Clampdown-web/agentscout` repo, and no `publish_after` or due-date logic
  exists in the repo's builders or workers (verified by direct file checks
  and code search). The queue and the morning listing batch live outside
  this repo (submit worker KV / ops docs). The person operating the queue
  must apply this rule there; this document is the in-repo record of it.
  Resolved Dec 5: the queue, maker emails and account log are on CEO
  Grok's computer — Grok verifies them, nothing further for this PR.

## Files carrying the 10-day copy (in this repo)

- `build_tasks.py` — submit page copy, thank-you message, JSON-LD,
  homepage tier, about page.
- `build_sponsor.py` — package grid shared by the submit/sponsor pages.
  `sponsor.html` itself is frozen and hand-maintained.
- `sponsor.html` — hand-edited (frozen by `build_sponsor.py`).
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
