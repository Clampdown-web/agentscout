#!/usr/bin/env python3
"""Print today's tiered link-check plan. No network and no file writes.

  python3 scripts/link_check_plan.py
  python3 scripts/link_check_plan.py --date 2026-12-09
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import link_health as lh  # noqa: E402


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    today = lh.pt_today()
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--date":
            if i + 1 >= len(argv):
                raise SystemExit("--date needs YYYY-MM-DD")
            today = dt.date.fromisoformat(argv[i + 1])
            i += 2
            continue
        if a.startswith("--date="):
            today = dt.date.fromisoformat(a.split("=", 1)[1])
            i += 1
            continue
        if a in ("--dry-run", "--tiered"):
            i += 1
            continue
        raise SystemExit(f"unknown arg {a}")
    tools = json.load(open("tools.json", encoding="utf-8"))
    health = lh.load()
    print(lh.format_header(today))
    total = 0
    linked = 0
    for kind in ("directory", "mcp"):
        pop = lh.population(tools, kind)
        chosen = lh.select(pop, health, today, "tiered")
        print(lh.format_plan(kind, pop, chosen, today))
        total += len(chosen)
        linked += sum(1 for tool in pop if lh.links_of(tool))
    print(f"total today {total} of {linked} linked tools")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
