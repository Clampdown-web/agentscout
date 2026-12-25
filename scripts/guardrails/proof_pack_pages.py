#!/usr/bin/env python3
"""Proof driver for scripts/pack_pages.py (TASK-75, PR #442 follow-up).

A clean CI checkout has neither bot-packages/25-agent-packs/zips/ (removed
in TASK-72 Phase 2) nor the gitignored .bot-zips-private/roles/ staging
dir, so the pack pages' ZIP inventory (file count / fileSize) has nothing
to read until the role ZIPs are built. This wrapper builds the 25 role
ZIPs into .bot-zips-private/roles/ first, verifies every one exists, then
runs pack_pages.write_pack_pages(). Whether any page actually changed is
judged by the caller (git diff --exit-code HEAD -- bot-store); a
byte-identical rebuild waives, any real page change fails closed.

Building the ZIPs also re-renders bot-packages/25-agent-packs/<slug>/ and
rewrites data/agent-packs-25.json. Those tracked paths are snapshotted
before the build and restored afterwards, so the proof leaves no tracked
file dirty outside bot-store/ (the diff target). The ZIPs themselves stay
in gitignored staging.

ZIP size parity: build_25_agent_packs.py writes deterministic package
contents (render_package has no dates/randomness); zip entry order and
header timestamps do not change total archive size, so a rebuilt ZIP
matches the committed page's fileSize (e.g. accountant.zip = 25460 B).

Usage: python3 scripts/guardrails/proof_pack_pages.py
Run from the repo root (the PR head checkout). Exit 0 when the ZIPs built
and the pages regenerated cleanly; exit 1 on any error or missing ZIP.
argv[0] contains 'scripts/', so build_extras' atexit search-index hook
stays off.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
ROLE_ZIPS = ROOT / ".bot-zips-private" / "roles"
# Tracked paths build_25_agent_packs.build() rewrites besides the ZIPs.
TRACKED_SNAPSHOT_PATHS = (
    ROOT / "bot-packages" / "25-agent-packs",
    ROOT / "data" / "agent-packs-25.json",
)


def _snapshot() -> dict[Path, bytes | None]:
    """Bytes of every file under the tracked snapshot paths (None = absent)."""
    snap: dict[Path, bytes | None] = {}
    for base in TRACKED_SNAPSHOT_PATHS:
        if base.is_dir():
            for path in sorted(base.rglob("*")):
                if path.is_file():
                    snap[path] = path.read_bytes()
        elif base.is_file():
            snap[base] = base.read_bytes()
        else:
            snap[base] = None
    return snap


def _restore(snap: dict[Path, bytes | None]) -> None:
    for base in TRACKED_SNAPSHOT_PATHS:
        if base.is_dir():
            shutil.rmtree(base)
        elif base.exists():
            base.unlink()
    for path, data in snap.items():
        if data is None:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _fail(reason: str) -> int:
    print(f"proof_pack_pages: FAILED: {reason}", file=sys.stderr)
    return 1


def main() -> int:
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(SCRIPTS))
    snap = _snapshot()
    try:
        try:
            import agent_pack_catalog
            import build_25_agent_packs
            import pack_pages
        except Exception as exc:  # noqa: BLE001 - fail closed on import error
            return _fail(f"could not import pack builders: {exc}")
        try:
            build_25_agent_packs.build()
        except Exception as exc:  # noqa: BLE001 - fail closed on build error
            return _fail(f"building role ZIPs failed: {exc}")
        slugs = [agent["slug"] for agent in agent_pack_catalog.AGENTS]
        missing = [
            slug
            for slug in slugs
            if not (ROLE_ZIPS / f"{slug}.zip").is_file()
            or (ROLE_ZIPS / f"{slug}.zip").stat().st_size == 0
        ]
        if missing:
            return _fail(f"role ZIPs missing/empty after build: {', '.join(missing)}")
        try:
            urls = pack_pages.write_pack_pages()
        except Exception as exc:  # noqa: BLE001 - fail closed on page error
            return _fail(f"write_pack_pages failed: {exc}")
        print(
            f"proof_pack_pages: built {len(slugs)} role ZIPs, "
            f"regenerated {len(urls)} pack pages"
        )
        return 0
    finally:
        _restore(snap)


if __name__ == "__main__":
    sys.exit(main())
