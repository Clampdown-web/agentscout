#!/usr/bin/env python3
"""Proof driver for an output-identical build_videos.py syntax fix.

The committed videos page carries later sitewide copy, so regenerating it
from the builder alone would rewrite published text. This driver accepts
the change only when build_videos.py compiles and the pull request's only
edit is joining the guide-card strings with +. It does not rewrite the page.

Usage: python3 scripts/guardrails/proof_videos.py <base-sha> <head-sha>
"""

from __future__ import annotations

import py_compile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _fail(reason: str) -> int:
    print(f"proof_videos: FAILED: {reason}", file=sys.stderr)
    return 1


def _blob(sha: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{sha}:build_videos.py"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout


def _joined(source: str) -> str:
    return source.replace("\n            + (", "\n            (").replace("\n            + f'", "\n            f'")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python3 scripts/guardrails/proof_videos.py <base-sha> <head-sha>", file=sys.stderr)
        return 1
    base, head = argv[1], argv[2]
    try:
        py_compile.compile(str(ROOT / "build_videos.py"), doraise=True)
    except py_compile.PyCompileError as exc:
        return _fail(f"build_videos.py does not compile: {exc}")
    before = _blob(base)
    after = _blob(head)
    if before is None or after is None:
        return _fail("could not read build_videos.py at the pull request commits")
    if _joined(after) != before:
        return _fail("build_videos.py changed more than the string joins")
    page = (ROOT / "videos" / "index.html").read_text(encoding="utf-8")
    if 'class="vh-badge vh-badge-dir"' not in page:
        return _fail("committed videos page is missing the guide 6 badge")
    print("proof_videos: build_videos.py compiles and the guide cards are unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
