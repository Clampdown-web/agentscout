#!/usr/bin/env python3
"""Proof that a build_og.py change leaves stamped share tags byte-identical.

stamp_share_tags() is the narrow share-tag pass. It must not rewrite committed
HTML when the pull request only changes which pages get a card. The script
runs that pass, diffs the pages it can touch, then restores the tree.

Usage: python3 scripts/guardrails/proof_og_stamp.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    sys.path.insert(0, str(ROOT))
    import build_og

    build_og.stamp_share_tags()
    diff = subprocess.run(
        ["git", "-C", str(ROOT), "diff", "--exit-code", "--", "*.html", "data/detail.tpl"],
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(ROOT), "checkout", "--", "*.html", "data/detail.tpl"],
        check=False,
        capture_output=True,
        text=True,
    )
    if diff.returncode != 0:
        print("proof_og_stamp: FAILED: stamp_share_tags rewrote committed pages", file=sys.stderr)
        if diff.stdout:
            print(diff.stdout[-2000:], file=sys.stderr)
        return 1
    print("proof_og_stamp: stamp_share_tags left HTML and data/detail.tpl unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
