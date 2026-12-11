# Link health

Owner policy, Dec 9 2026. The checkers record what they saw. They do not send email.

## What happens to a tool

1. Clearly dead tools are marked unavailable the day the check sees the signal, and a row is appended to `data/maker_unavailable_queue.json`. Dead signals are: the domain does not resolve (NXDOMAIN), HTTP 410, a parked or for-sale page, a GitHub repo that returns 404 when the listing site is not up, and a GitHub repo `data/github.json` marks `archived` when the listing site is not up.
2. Temporary failures wait for 3 failed checks on 3 consecutive days. Then the tool is marked unavailable and a queue row is appended. Temporary failures are timeouts, HTTP 5xx, HTTP 406, a TLS error, and a plain 404 on a domain that still resolves. A 403 or 429 that the existing probe already treats as reachable (the site answered and blocked the checker) stays ok and does not start a streak. A TLS failure is temporary even though the probe stores that case as 403.
3. Nothing in this repo sends the maker email. The check writes the queue file and `docs/maker-unavailable-email-template.md` is the draft. A bot sends the note after the owner approves the template.
4. If the tool is still failing 14 days after `email_queued_on` and the row has no `resolved_on`, the listing leaves the directory, category pages, search, and the sitemap. The tool page stays. It is noindex, it says "This tool appears to be unavailable", and it links to 3 other tools in the same category. Pages are never deleted. A passing check clears the streak, `unavailable_since`, and `hidden_since`, and the listing comes back.
5. A person can set `resolved_on` (a `YYYY-MM-DD`) on that slug in `data/link_health.json`. The checker keeps the field and does not hide the tool or queue another email for that incident. The next passing check clears it.

Manual `link_status`, `maturity`, and `status_note` on `tools.json` are unchanged. The health file does not rewrite the catalog.

## Who is checked

- A tool whose `added` date is within the last 30 days is checked every day.
- A tool that is already failing or unavailable is checked every day.
- Every other linked tool sits in one of 7 stable slices: `SHA-256(slug)` as an integer, mod 7, compared with `date.weekday()` (Monday is 0, Sunday is 6). Each of those tools is checked once a week.
- The same rule covers non-MCP listing links (`scripts/check_tool_links.py`) and the MCP server link check (`scripts/check_mcp_links.py`).
- The GitHub Actions MCP handshake job (`mcp-response-rate` workflow) stays a separate daily job. This cadence does not change it.

`--tiered` is the default. `--all` checks every linked tool. `--dry-run` prints the plan and does not open the network or write files. `--slug` rechecks one tool and still updates that slug's health row.

The ~1,600 a day figure is the steady state, when most of the catalog is older than 30 days. A bulk import that is still inside that window is checked every day, so the count stays higher until those `added` dates age out. `python3 scripts/link_check_plan.py` prints the real count for today.

Each run updates only the slugs it probed. Other rows in `data/link_health.json` stay as they were. A second run on the same Pacific day replaces that day's result instead of adding another streak day.

## Files

`data/link_health.json` is keyed by slug. Each row has `last_checked` (Pacific date), `last_ok`, `fail_streak`, `first_failed`, `last_status`, `last_code`, `last_note`, `classification` (`ok`, `temporary`, or `dead`), `unavailable_since`, `email_queued_on`, `hidden_since`, and `resolved_on` when someone set it.

The tool page "Links checked" date is that slug's `last_checked`. When the slug has no row yet, the page keeps `tools.json` `verified`.

`data/maker_unavailable_queue.json` is a list. A new object is appended when a tool becomes unavailable: `slug`, `name`, `email` (from `maker_email`, `email`, `contact_email`, or `submitter_email` when `tools.json` has one), `reason`, `first_failed`, `queued_on`.

`data/mcp_link_status.json` and `data/tool_link_status.json` still store the HTTP row. A tiered run merges the slugs it probed and leaves the others. `--all` replaces every row. In the MCP file, `checked` is the time of the newest run of any kind (tiered, `--slug`, `--missing`, `--all`), `checked_by_slug` is when each row was last probed, and `full_pass` is the last `--all`. A row with no `checked_by_slug` entry counts as probed at `full_pass`. `/mcp/status/` shows `checked` in its headline and each row's own time in the table. Before Dec 11 2026 only `--all` moved `checked`, so every tiered morning left the page on the Dec 9 full pass. The per-tool date used on the page is still `last_checked`.

## Status page

`build_status.py` adds a Link health section to the status dashboard and a `link_health` object on `status.json`: checked today by tier, ok / temporary / dead counts on file, unavailable count, hidden count, email-queue count, and a table of unavailable tools with streak and since-date.

An unavailable tool shows a "May be unavailable" badge on its page and on directory cards, using the existing warn badge. A hidden tool is noindex, keeps its page, and drops out of listings.

## 4 AM build

Run the two checkers, then rebuild the site. Order:

```
python3 scripts/check_mcp_links.py --tiered
python3 scripts/check_tool_links.py --tiered
python3 build_site.py
```

`--tiered` is the default, so the flag can be omitted. Use `--dry-run` on either checker, or `python3 scripts/link_check_plan.py`, to print today's counts without probing.

Servers published after the MCP link check have no row, so they show "not yet checked" until the next morning. Run `python3 scripts/check_mcp_links.py --missing` after the publish step: it probes only the MCP servers with no row in `data/mcp_link_status.json` and does nothing when none are missing. Do it before `build_site.py`.

Do not point this cadence at the MCP handshake workflow. That job stays daily.
