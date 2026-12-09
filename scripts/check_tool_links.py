#!/usr/bin/env python3
"""Official-link check for non-MCP directory tools.

Uses the same probe as scripts/check_mcp_links.py (bot HEAD/GET, browser retry
on hard statuses, http-to-https retry) plus the dead-signal helpers. MCP servers
are left to check_mcp_links.py.

--tiered is the default: tools added in the last 30 days and tools already
failing are checked daily; every other linked tool is checked on the weekday
that matches hash(slug) % 7. --all forces a full pass. --dry-run prints the
plan and does not open the network or write files.

Writes data/tool_link_status.json for the tools this run probed, and updates
data/link_health.json only for those slugs. It does not rewrite tools.json.
The per-tool "Links checked" date is last_checked in data/link_health.json.

Usage:
  python3 scripts/check_tool_links.py
  python3 scripts/check_tool_links.py --dry-run
  python3 scripts/check_tool_links.py --all
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.abspath(os.environ.get("AGENTSCOUT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import concurrent.futures as cf  # noqa: E402
from collections import Counter  # noqa: E402

from check_mcp_links import inspect_link, is_down, _status_row  # noqa: E402
import link_health as lh  # noqa: E402


def _write(doc):
    os.makedirs("data", exist_ok=True)
    open("data/tool_link_status.json", "w", encoding="utf-8").write(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    opts = lh.parse_args(argv)
    tools = json.load(open("tools.json", encoding="utf-8"))
    full = lh.population(tools, "directory")
    pop = full
    if opts.only:
        want = set(opts.only)
        pop = [x for x in pop if x["slug"] in want]
        missing = want - {x["slug"] for x in pop}
        if missing:
            raise SystemExit("unknown slug: " + ", ".join(sorted(missing)))
    health = lh.load()
    today = lh.pt_today()
    if opts.only:
        chosen = [(x, "slug") for x in pop if lh.links_of(x)]
    else:
        chosen = lh.select(pop, health, today, "all" if opts.mode == "all" else "tiered")
    print(lh.format_header(today))
    print(lh.format_plan("directory", full, chosen, today))
    if opts.dry:
        print("dry-run: no network, no files written")
        return 0
    jobs = {}
    for tool, _tier in chosen:
        for key, url in lh.links_of(tool).items():
            jobs[(tool["slug"], key)] = url
    raw = {}
    with cf.ThreadPoolExecutor(24) as ex:
        pending = {ex.submit(inspect_link, url): key for key, url in jobs.items()}
        for future in cf.as_completed(pending):
            raw.setdefault(pending[future][0], {})[pending[future][1]] = future.result()
    out = {slug: _status_row(parts) for slug, parts in raw.items()}
    archived = lh.archived_slugs()
    obs = {}
    for slug, parts in raw.items():
        found = lh.observation(parts, archived, slug)
        if found:
            obs[slug] = found
    queue = lh.load_queue()
    tiers = Counter(tier for _tool, tier in chosen if tier in ("new", "failing", "weekly"))
    by = {tool["slug"]: tool for tool, _tier in chosen}
    results = lh.apply_observations(health, obs, by, today, "directory", tiers, queue, update_last_run=not opts.only)
    if opts.mode == "all" and not opts.only:
        doc = {
            "checked": lh.pt_stamp(),
            "tz": "America/Los_Angeles",
            "results": dict(sorted(out.items())),
        }
    else:
        try:
            doc = json.load(open("data/tool_link_status.json", encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            doc = {"tz": "America/Los_Angeles", "results": {}}
        res = doc.setdefault("results", {})
        for slug, row in out.items():
            res[slug] = row
        doc["results"] = dict(sorted(res.items()))
        doc["last_run"] = lh.pt_stamp()
    _write(doc)
    lh.save(health)
    lh.save_queue(queue)
    bad = sum(1 for row in out.values() if is_down(row))
    print(
        f"checked {len(jobs)} links / {len(out)} non-MCP tools, "
        f"{len(out) - bad} reachable, {bad} broken; "
        f"ok {results.get('ok', 0)}, temporary {results.get('temporary', 0)}, dead {results.get('dead', 0)}; "
        f"checked {lh.pt_stamp()} PT"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
