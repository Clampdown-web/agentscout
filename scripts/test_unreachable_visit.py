#!/usr/bin/env python3
"""Unavailable tool pages hide the Visit button and say the site is unreachable."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import link_health as lh


def main():
    health = json.loads((ROOT / "data" / "link_health.json").read_text(encoding="utf-8"))
    tools = {x["slug"]: x for x in json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))}
    rows = health.get("tools") or {}
    checked = 0
    bad = []
    for slug, row in rows.items():
        if not lh.is_unavailable_row(row) or lh.is_hidden_row(row):
            continue
        page = ROOT / "tools" / f"{slug}.html"
        if not page.is_file():
            continue
        html = page.read_text(encoding="utf-8", errors="replace")
        checked += 1
        if 'class="btn primary"' in html and "Visit " in html:
            bad.append(f"{slug}: Visit button still published")
        note = str((tools.get(slug) or {}).get("status_note") or "").strip()
        has_note = (
            "Site currently unreachable." in html
            or "no longer reachable" in html
            or (note and note[:48] in html)
        )
        if not has_note:
            bad.append(f"{slug}: missing unreachable note")
        if len(bad) >= 8:
            break
    assert checked, "no unavailable tool pages found"
    assert not bad, "unreachable listings still linked:\n" + "\n".join(bad)
    print(f"unreachable visit ok: {checked} unavailable tool pages")


if __name__ == "__main__":
    main()
