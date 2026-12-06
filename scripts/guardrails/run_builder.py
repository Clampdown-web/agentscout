#!/usr/bin/env python3
"""Run a builder's run() entry point without the atexit search-index hook.

build_extras registers an atexit hook that rebuilds the site search index
unless argv[0] contains 'scripts/'. Running a builder directly (python3
build_featured.py) trips that hook: the proof would rebuild the search
index on every run -- slow, and a failure there would fail the proof even
though the search index is not one of the outputs being proven. Running
through this script (under scripts/guardrails/) keeps the hook off, so the
proof regenerates only the builder's own outputs.

Usage: python3 scripts/guardrails/run_builder.py <module>
The module is imported from the repo root and its run() is called. Only
invoked by pr_check.py's PROOF_COMMANDS table, with a hardcoded module.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python3 scripts/guardrails/run_builder.py <module>", file=sys.stderr)
        return 1
    sys.path.insert(0, str(ROOT))
    module = importlib.import_module(argv[1])
    module.run()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
