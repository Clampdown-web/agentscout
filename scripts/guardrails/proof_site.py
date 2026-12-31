#!/usr/bin/env python3
"""Proof driver for build_site.py.

Badge-only changes still go through proof_badges.py. A slug-pin change is
accepted only when the diff is confined to the SLUG_PIN line, the published
PPEPLUS page stays at tools/aia-mcp-by-ppeplus-ltd.html, and the recomputed
name slug is not written as a new page.

Usage: python3 scripts/guardrails/proof_site.py <base-sha> <head-sha>
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIN_NAME = "G.A.I.nMark™ by PPEPLUS LTD"
PIN_SLUG = "aia-mcp-by-ppeplus-ltd"
HUNK_RE = re.compile(r"^@@ ")


def _fail(reason: str) -> int:
    print(f"proof_site: FAILED: {reason}", file=sys.stderr)
    return 1


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _changed_lines(base: str, head: str) -> list[str] | None:
    result = _git("diff", "-U0", f"{base}...{head}", "--", "build_site.py")
    if result.returncode != 0:
        return None
    lines: list[str] = []
    for line in (result.stdout or "").splitlines():
        if line.startswith(("+++", "---")) or HUNK_RE.match(line):
            continue
        if line.startswith(("+", "-")):
            lines.append(line)
    return lines


def _slug_pin_only(base: str, head: str) -> bool:
    lines = _changed_lines(base, head)
    if not lines:
        return False
    return all("SLUG_PIN=" in line for line in lines)


def _prove_slug_pin() -> int:
    source = (ROOT / "build_site.py").read_text(encoding="utf-8")
    if f'"{PIN_NAME}":"{PIN_SLUG}"' not in source:
        return _fail("SLUG_PIN does not keep the published PPEPLUS slug")
    derived = re.sub(r"[^a-z0-9]+", "-", PIN_NAME.lower()).strip("-")
    if derived == PIN_SLUG:
        return _fail("the display name already derives the published slug")
    page = ROOT / "tools" / f"{PIN_SLUG}.html"
    if not page.is_file():
        return _fail(f"published page tools/{PIN_SLUG}.html is missing")
    if (ROOT / "tools" / f"{derived}.html").exists():
        return _fail(f"unexpected page tools/{derived}.html")
    try:
        tools = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - fail closed without the catalog
        return _fail(f"could not read tools.json: {exc}")
    match = next((item for item in tools if isinstance(item, dict) and item.get("id") == 6833), None)
    if not match or match.get("name") != PIN_NAME or match.get("slug") != PIN_SLUG:
        return _fail("listing 6833 does not keep the published name and slug")
    print(f"proof_site: listing 6833 keeps /tools/{PIN_SLUG}.html")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python3 scripts/guardrails/proof_site.py <base-sha> <head-sha>", file=sys.stderr)
        return 1
    base, head = argv[1], argv[2]
    if _slug_pin_only(base, head):
        return _prove_slug_pin()
    badge = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "guardrails" / "proof_badges.py"), base, head],
        cwd=str(ROOT),
    )
    return badge.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv))
