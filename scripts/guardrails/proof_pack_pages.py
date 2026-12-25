#!/usr/bin/env python3
"""Proof driver for scripts/pack_pages.py (TASK-75, PR #442 follow-up).

A clean CI checkout has neither bot-packages/25-agent-packs/zips/ (removed
in TASK-72 Phase 2) nor the gitignored .bot-zips-private/roles/ staging
dir, so the pack pages' ZIP inventory (file count / fileSize) has nothing
to read until the role ZIPs are built. This wrapper builds the 25 role
ZIPs into .bot-zips-private/roles/ first, verifies every one exists, then
runs pack_pages.write_pack_pages(), then compares only the pack-owned
output of each regenerated page against the committed page: <title>,
meta description, canonical, the @graph JSON-LD, and the <main> body
(the exact shell() arguments pack_pages owns), ignoring the sitewide
post-process passes a raw rewrite strips (header/footer/nav, sponsor
rails, consent, fonts, the pagefind <span id="pfm"> injected inside
<main>, ...). The committed pages are restored afterwards either way,
so the caller's git diff stays clean; a pack-owned mismatch exits 1
and fails closed.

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
and every page's pack-owned output matches the committed page; exit 1
on any error, missing ZIP, or pack-owned mismatch.
argv[0] contains 'scripts/', so build_extras' atexit search-index hook
stays off.
"""

from __future__ import annotations

import os
import re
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


# Pack-owned regions: everything pack_pages passes to build_extras.shell()
# (title, description, canonical, body, JSON-LD graph). Everything else on
# a committed page is sitewide shell/post-process output that a raw
# write_pack_pages() rewrite legitimately lacks, so it is not compared.
_TITLE = re.compile(r"<title>(.*?)</title>", re.S)
_DESCRIPTION = re.compile(r'<meta name="description" content="([^"]*)"')
_CANONICAL = re.compile(r'<link rel="canonical" href="([^"]*)"')
_LD_JSON = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
_MAIN = re.compile(r"<main[^>]*>(.*)</main>", re.S)
# Pagefind metadata span the sitewide pass injects at the end of <main>.
_PFM = re.compile(r'<span id="pfm" hidden>(?:<span[^>]*>[^<]*</span>)*</span>')


def _pack_owned(html: str) -> dict[str, str | None]:
    """The pack-owned regions of one pack page (see above).

    A page with no <main> has no shell structure to split, so the whole
    file is pack-owned (test fixtures); comparing it against a shelled
    page mismatches on every region, failing closed.
    """
    main = _MAIN.search(html)
    if main is None:
        return {"page": html}
    graph = next(
        (m.group(1) for m in _LD_JSON.finditer(html) if '"@graph"' in m.group(1)),
        None,
    )
    title = _TITLE.search(html)
    description = _DESCRIPTION.search(html)
    canonical = _CANONICAL.search(html)
    return {
        "title": title.group(1) if title else None,
        "description": description.group(1) if description else None,
        "canonical": canonical.group(1) if canonical else None,
        "json-ld": graph,
        "main": _PFM.sub("", main.group(1)),
    }


def _mismatches(
    committed: dict[str, bytes | None], slugs: list[str]
) -> list[str]:
    """Pack-owned differences between committed and regenerated pages."""
    problems = []
    for slug in slugs:
        page = ROOT / "bot-store" / slug / "index.html"
        before = committed.get(slug)
        if before is None:
            problems.append(f"{slug}: no committed page to compare against")
            continue
        if not page.is_file():
            problems.append(f"{slug}: regeneration wrote no page")
            continue
        old = _pack_owned(before.decode("utf-8"))
        new = _pack_owned(page.read_text(encoding="utf-8"))
        for region in sorted(set(old) | set(new)):
            if old.get(region) != new.get(region):
                problems.append(f"{slug}: pack-owned {region} changed")
    return problems


def _fail(reason: str) -> int:
    print(f"proof_pack_pages: FAILED: {reason}", file=sys.stderr)
    return 1


def main() -> int:
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(SCRIPTS))
    snap = _snapshot()
    committed: dict[str, bytes | None] = {}
    slugs: list[str] = []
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
        for slug in slugs:
            page = ROOT / "bot-store" / slug / "index.html"
            committed[slug] = page.read_bytes() if page.is_file() else None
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
        problems = _mismatches(committed, slugs)
        if problems:
            return _fail(
                "pack-owned output differs from committed pages: "
                + "; ".join(problems)
            )
        print(
            f"proof_pack_pages: built {len(slugs)} role ZIPs, "
            f"regenerated {len(urls)} pack pages, pack-owned output "
            "matches committed pages"
        )
        return 0
    finally:
        # Restore the committed pages: the raw rewrite lacks the
        # sitewide post-process passes, so leaving it in place would
        # dirty all 25 files even when the proof passes.
        for slug, data in committed.items():
            page = ROOT / "bot-store" / slug / "index.html"
            if data is None:
                page.unlink(missing_ok=True)
            else:
                page.parent.mkdir(parents=True, exist_ok=True)
                page.write_bytes(data)
        _restore(snap)


if __name__ == "__main__":
    sys.exit(main())
