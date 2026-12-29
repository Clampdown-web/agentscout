# MCP response rate

The daily link check answers a different question from this probe. `scripts/check_mcp_links.py` requests each MCP listing’s website and GitHub URL with HTTP HEAD, then GET, and writes `data/mcp_link_status.json`. `build_aicite.py` (`mcp_reachability`) and `build_status.py` turn that file into the “checked servers live” line on `/mcp/`, `llms.txt`, and `status.json`. That work landed in PR #97 (`0768c85d`, “Cite the daily MCP reachability check for AI answers”). A live homepage is not an MCP handshake.

`api/products.json` is the paid catalog (packages, add-ons, bot templates, agent packs, reports). `scripts/publish_gate.py` checks that `cloudflare-mcp-worker/products_snapshot.json` matches it byte for byte. It is not the MCP directory. The directory is `tools.json`. Rich endpoint notes, when a listing has them, are `tool_rich.json` → `mcp.endpoint` and `mcp.transport`.

There is no GitHub Actions schedule for the link check. `.github/workflows/production-smoke.yml` only GETs the live site. This probe is a separate daily workflow so that smoke job stays read-only.

## 1. Probe

`scripts/mcp_response_rate.py` classifies every `tools.json` row whose category is `MCP servers`.

A server is **remote** when we already have a public `http` or `https` endpoint:

- `tool_rich.json` `mcp.endpoint`, when the value is an `http` or `https` URL. A non-HTTP endpoint (stdio, `npx`, a local command) is **local only**.
- Otherwise a unique match against the public registry at `registry.modelcontextprotocol.io` (`version=latest`). The join is an exact website URL (`url` or `website` vs `websiteUrl`, query and fragment ignored) or an exact `owner/repo` GitHub path. If two registry rows or two listings share that key, the join is dropped. A shared repo such as `modelcontextprotocol/registry` must not attach someone else’s remote to our MCP Registry listing.
- Registry `remotes[]` of type `streamable-http` or `sse`. A `{var}` in the URL is filled only from that remote’s default. Streamable HTTP wins over SSE when both are concrete. The URL is screened with the same public-address rule as `scripts/check_mcp_links.py` (`public`): private, loopback, link-local, and metadata addresses are not requested.

A unique match whose packages are stdio and which has no concrete remote is **local only**. Anything else stays unclassified. Unclassified is “Not yet checked”, not a failure. Local-only servers are not requested and are not counted as down.

For each remote server the probe sends only:

1. JSON-RPC `initialize` (`protocolVersion` `2025-06-18`, client `AgentScoutBot` 1.0, empty capabilities). One retry if the server reports a different supported protocol version.
2. The `notifications/initialized` notification. That is the handshake, not a tool call.
3. `tools/list` with no arguments.

`tools/call` is not a permitted method. The client refuses any other method before it touches the network. No tool is invoked, including read-only tools.

Request headers: `Accept: application/json, text/event-stream`, `Content-Type: application/json`, `User-Agent: AgentScoutBot/1.0 (+https://agentscouthq.com)`, `Origin: https://agentscouthq.com`, and `MCP-Protocol-Version`. `Mcp-Session-Id` is echoed when the server sets it and is not written to disk. No `Authorization` header and no environment credentials. A query string that looks like an API key, token, secret, or password is skipped and not stored.

Streamable HTTP is a POST. The body may be JSON or an SSE `event: message` payload. SSE opens the event stream, reads the `endpoint` event, and POSTs the same JSON-RPC there. Redirects are followed only while every hop stays public, and stop at a non-public target.

Each attempt records: pass/fail outcome, HTTP status, latency (milliseconds, all requests in the attempt), protocol version, tool count, and a reason. Outcomes:

| Outcome | Meaning |
| --- | --- |
| `responded` | `initialize` returned a `protocolVersion` and `tools/list` returned a `tools` array (empty is fine). |
| `needs_auth` | HTTP 401 or 403, or a JSON-RPC error that says authentication is required. This is not “down”. |
| `failed` | Anything else we could not treat as MCP. |

Reason categories: `timeout`, `auth`, `not_mcp`, `tls`, `dns`, `http_5xx`, `http_4xx`, `protocol` (JSON-RPC error that is not auth), `connection`, `non_public` (we refused the address or a redirect). Timeout is 10 seconds per request. Politeness: about 5 requests per second across the whole run, at most one request per second to a single host, and at most 8 servers per host in one run. Extra servers on a busy host are deferred to a later day instead of being marked down.

The registry walk stops at 1,200 pages (100 servers each) or at the end cursor, whichever comes first. A run that hits the cap still probes the matches it has and does not delete local-only rows from the summary. The daily job probes at most 600 remote servers. `data/mcp-health/state.json` stores the next slug and any host-capped deferrals so the slice rotates. Local-only rows are refreshed from the classification and are not part of that 600.

## 2. Storage

Append-only history is `data/mcp-health/YYYY-MM.jsonl`, one JSON object per line, no response body, no tool names, no session id:

```json
{"endpoint":"https://example.com/mcp","http_status":200,"latency_ms":180,"outcome":"responded","protocol_version":"2025-06-18","reason":null,"slug":"example","tool_count":3,"transport":"streamable-http","ts":"2026-11-11T15:15:02Z"}
```

Timestamps are UTC. A month at 600 probes a day is on the order of 3–6 MB, which GitHub Pages can serve. The script does not delete old months. If a file grows past a few megabytes, drop months older than 90 days in a later change; the summary is rebuilt from whatever lines remain.

`data/mcp-health/summary.json` is derived. For each remote slug it stores probe count, last checked, last success, last outcome, and 7-day and 30-day counts. The response rate denominator is `responded` plus `failed` in that window. `needs_auth` is excluded, so an auth wall does not lower the rate. `rate_7d` and `rate_30d` are the responded share of that denominator, rounded to three decimals. Local-only rows are `{disposition, display, probes}` only.

`display` is what a page is allowed to say:

| `display` | Badge |
| --- | --- |
| `rate` | `Responded {ok_30d}/{n_30d} checks in last 30 days` |
| `needs_auth` | `Needs auth` |
| `local_only` | `Local only` |
| `insufficient` | `Not yet checked` |

`rate` requires at least 3 probes in the last 30 days that are responded or failed. `needs_auth` requires at least 3 probes in the window and no successful handshake (every probe was auth, or auth never cleared the 3-probe bar for a rate). Fewer than 3 probes is `insufficient`. Missing from the summary means the same thing: not yet checked. `badge_text()` in the script is the only wording phase 2 should print.

A partial registry download does not delete local-only rows already in the summary. A complete download replaces them.

## 3. Display

Tool pages, `categories/mcp-servers.html`, and the ranked MCP lists are generated (`build_rich.py`, `build_mcp_tasks.py`, `build_best.py`, `build_landing.py` for the `s/` MCP lists, and the category build in `build_extras.py`). They read `data/mcp-health/summary.json`. This checkout has `categories/mcp-servers.html` and no `mcp-servers-p2`…`p21` files. The rest of a heavy category loads from `categories/mcp-servers.more.json`.

- On each `tools/{slug}.html`, a badge in the existing `.badges` / `.b` style, using `badge_text()`. No percentage and no “down” when `display` is `insufficient`.
- On `/mcp/` task lists and `best/mcp-servers*.html` (and the same kind of ranked MCP list under `best/` and `s/`), a “Responds” sort that only orders servers whose `display` is `rate`, by `rate_30d` then `n_30d`. Everyone else keeps today’s order (GitHub stars, then ratings, then recent push, then maturity in `build_mcp_tasks.py`). A thin sample must not jump the list. The recommended order stays that star ranking; Responds is the extra sort.
- Do not rewrite the PR #97 reachability sentence. Link-check “live” and MCP “responded” stay separate facts.
- `/mcp/status/`, the reachability quick answer on `/mcp/` pages, and `llms.txt` also show a running handshake count from `summary.json`, as its own sentence beside that line. It counts remote servers with at least one initialize + tools/list probe (answered with a tools list, asked for auth, or failed). Local-only servers are outside that denominator. Until every remote server has been probed, the line says “checked so far” and does not state a catalog-wide percentage. Once that first pass is done, a share is of remote servers handshake-checked, not of every listed MCP server.
- If CSS is added, bump `ASSET_V` and regenerate the `?v=` stamps. Do not weaken CSP or Turnstile.

`summary.json` is the input. Absence of a slug is “Not yet checked”.

## 4. Schedule

`.github/workflows/mcp-response-rate.yml` runs at 15:15 UTC (7:15 AM Pacific during standard time, 8:15 AM during daylight time) and on `workflow_dispatch`. It checks out the repo, runs:

```bash
python3 scripts/mcp_response_rate.py --limit 600
```

When `data/mcp-health/` changed, it restamps the pages that read that directory (badges, Responds attributes, the Our check block, and the handshake count) and commits those pages with the health files. The branch is `bot/mcp-health-<Pacific date>-<run id>`, cut from `origin/main` at commit time, as `github-actions[bot]`. It does not push to `main`. If builders would add a sitemap URL, the job fails and does not open a pull request. The daily cap on new indexable pages still applies and is expected to be zero here.

An older open `bot/mcp-health-*` pull request is carried forward (its jsonl rows and `state.json`) before the probe, then closed with a comment once the new pull request exists, so only one is open and an unmerged day is not dropped.

A pull request opened with `GITHUB_TOKEN` starts `pull_request` workflows, but those runs finish as `action_required` and never execute. The ruleset requires the `guardrails` check on the pull request (`gh pr checks` on #454 showed only CodeQL). `workflow_dispatch` runs succeed on the head commit and still do not appear in that pull-request check rollup, so squash auto-merge never fires and the next day's run closes the pull request. The job approves the held `pull_request` runs, dispatches the same checks as `refresh-pr-builds` (`guardrails.yml`, `security.yml`, `gitleaks.yml`, and `codeql.yml`) as a backup, and waits until the pull request itself reports `guardrails` success. Squash auto-merge is enabled only after that. A failure or a timeout leaves the pull request open and fails the job. The ruleset itself only requires `guardrails`. No new secret is required for that. If `MCP_HEALTH_PR_TOKEN` is already stored, the pull request is opened with that token and those `pull_request` workflows run instead of the dispatch. The repository's Allow auto-merge setting has to be on for the queued squash to merge. An empty tree does not open a pull request. No deploy, no Cloudflare worker changes. The link-check script is unchanged.

### Run locally

From the repo root, with network access:

```bash
python3 scripts/mcp_response_rate.py --limit 20 --dry-run
python3 scripts/mcp_response_rate.py --limit 600
```

`--dry-run` performs the handshakes and prints counts. It does not write history. Omit `--dry-run` to append `data/mcp-health/YYYY-MM.jsonl`, rebuild `summary.json`, and advance `state.json`. Tests use a local mock server and do not open the network:

```bash
python3 scripts/test_mcp_response_rate.py
```
