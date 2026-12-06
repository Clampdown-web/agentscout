#!/usr/bin/env python3
"""Proof driver for the build_site.py / build_extras.py Sponsored-badge change.

Re-applies the badge insertion from build_site.py to every committed
tools/*.html page, using the PR head's own code: the badge ``if`` statement
is AST-extracted from the head's build_site.py and executed per page with
the head's build_extras paid_* functions. Whether any page actually changed
is judged by the caller (git diff --exit-code); this script only re-applies
the logic and reports how many pages it touched.

Soundness: the badge logic is the only code this driver exercises, so it
also checks CONFINEMENT -- the PR's diff to build_site.py and
build_extras.py must touch only the badge code (the badge ``if`` plus its
comment block in build_site.py; the paid_featured_slugs / paid_badge
functions in build_extras.py). A PR that changes anything else in those
files fails confinement and this script exits non-zero, so the caller keeps
the source_outputs failure instead of waiving it. That is the whole point:
without confinement, any future build_site.py change would be waved through
whenever no paid entries are live.

Usage: python3 scripts/guardrails/proof_badges.py <base-sha> <head-sha>
Run from the repo root (the PR head checkout). Exit 0 when confinement
passed and the badge logic was applied cleanly; exit 1 on any error,
confinement failure, or unexpected state. The atexit search-index hook in
build_extras stays off because argv[0] contains 'scripts/'.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

# build_extras functions this driver exercises. paid_rel_slugs is older
# (pre-existing on main) and is NOT badge code, so it is deliberately out.
BADGE_FUNCTIONS = ("paid_featured_slugs", "paid_badge")


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _fail(reason: str) -> int:
    print(f"proof_badges: FAILED: {reason}", file=sys.stderr)
    return 1


def _hunks(base: str, head: str, path: str) -> list[tuple[int, int, int, int]] | None:
    """(old_start, old_count, new_start, new_count) per diff hunk, or None on error."""
    result = _git("diff", "-U0", f"{base}...{head}", "--", path)
    if result.returncode != 0:
        return None
    hunks: list[tuple[int, int, int, int]] = []
    for line in (result.stdout or "").splitlines():
        match = HUNK_RE.match(line)
        if not match:
            continue
        old_start = int(match.group(1))
        old_count = int(match.group(2)) if match.group(2) is not None else 1
        new_start = int(match.group(3))
        new_count = int(match.group(4)) if match.group(4) is not None else 1
        hunks.append((old_start, old_count, new_start, new_count))
    return hunks


def _line_in_ranges(line: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= line <= end for start, end in ranges)


def _badge_ranges_build_site(source: str) -> list[tuple[int, int]] | None:
    """Allowed line ranges for build_site.py: the badge ``if`` plus the
    comment block directly above it. None when the badge ``if`` is absent."""
    tree = ast.parse(source)
    lines = source.splitlines()
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        segment = ast.get_source_segment(source, node) or ""
        if "paid_featured_slugs" not in segment and "paid_badge" not in segment:
            continue
        start = node.lineno
        while start > 1 and lines[start - 2].strip().startswith("#"):
            start -= 1
        return [(start, node.end_lineno)]
    return None


def _badge_ranges_build_extras(source: str) -> list[tuple[int, int]] | None:
    """Allowed line ranges for build_extras.py: the paid_featured_slugs /
    paid_badge functions, plus a directly-preceding _PAID_* cache assignment.
    None when neither function exists."""
    tree = ast.parse(source)
    ranges: list[tuple[int, int]] = []
    body = tree.body
    for index, node in enumerate(body):
        if not isinstance(node, ast.FunctionDef) or node.name not in BADGE_FUNCTIONS:
            continue
        start = node.lineno
        if index > 0:
            prev = body[index - 1]
            if isinstance(prev, ast.Assign) and prev.end_lineno == node.lineno - 1:
                targets = [t.id for t in prev.targets if isinstance(t, ast.Name)]
                if targets and all(name.startswith("_PAID") for name in targets):
                    start = prev.lineno
        ranges.append((start, node.end_lineno))
    return ranges or None


def _show(base: str, path: str) -> str | None:
    result = _git("show", f"{base}:{path}")
    if result.returncode != 0:
        return None
    return result.stdout


def _confined(base: str, head: str, path: str, kind: str) -> tuple[bool, str]:
    """True when the base...head diff for path touches only badge-code lines.
    Removed lines are checked against the base file's ranges, added lines
    against the head file's ranges. A file with no diff is trivially confined."""
    hunks = _hunks(base, head, path)
    if hunks is None:
        return False, f"could not diff {path}"
    if not hunks:
        return True, "no diff"
    head_source = (ROOT / path).read_text(encoding="utf-8")
    base_source = _show(base, path)
    if kind == "build_site":
        head_ranges = _badge_ranges_build_site(head_source)
        base_ranges = _badge_ranges_build_site(base_source) if base_source is not None else []
    else:
        head_ranges = _badge_ranges_build_extras(head_source)
        base_ranges = _badge_ranges_build_extras(base_source) if base_source is not None else []
    if head_ranges is None:
        return False, f"badge code not found in head {path}"
    if base_ranges is None:
        base_ranges = []
    for old_start, old_count, new_start, new_count in hunks:
        for line in range(old_start, old_start + old_count):
            if not _line_in_ranges(line, base_ranges):
                return False, f"{path} diff removes line {line}, outside badge code"
        for line in range(new_start, new_start + new_count):
            if not _line_in_ranges(line, head_ranges):
                return False, f"{path} diff adds line {line}, outside badge code"
    detail = ", ".join(f"{start}-{end}" for start, end in head_ranges)
    return True, f"diff confined to badge code ({detail})"


def _badge_statement(source: str) -> str | None:
    """The badge ``if`` statement from build_site.py, dedented for exec.
    None unless exactly one such statement exists."""
    tree = ast.parse(source)
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        segment = ast.get_source_segment(source, node) or ""
        if "paid_featured_slugs" in segment or "paid_badge" in segment:
            found.append(segment)
    if len(found) != 1:
        return None
    return textwrap.dedent(found[0])


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python3 scripts/guardrails/proof_badges.py <base-sha> <head-sha>", file=sys.stderr)
        return 1
    base, head = argv[1], argv[2]
    for path, kind in (("build_site.py", "build_site"), ("build_extras.py", "build_extras")):
        ok, detail = _confined(base, head, path, kind)
        if not ok:
            return _fail(detail)
        print(f"proof_badges: confinement ok for {path} ({detail})")

    build_site_source = (ROOT / "build_site.py").read_text(encoding="utf-8")
    statement = _badge_statement(build_site_source)
    if statement is None:
        return _fail("badge if statement not found (or ambiguous) in build_site.py")
    sys.path.insert(0, str(ROOT))
    try:
        import build_extras
    except Exception as exc:  # noqa: BLE001 - fail closed on any import problem
        return _fail(f"could not import build_extras: {exc}")
    try:
        tools = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - fail closed without the catalog
        return _fail(f"could not read tools.json: {exc}")
    by_slug = {item.get("slug"): item for item in tools if isinstance(item, dict)}

    pages = sorted((ROOT / "tools").glob("*.html"))
    if not pages:
        return _fail("no tools/*.html pages found")
    changed = 0
    for page in pages:
        slug = page.stem
        original = page.read_text(encoding="utf-8")
        namespace: dict = {
            "re": re,
            "build_extras": build_extras,
            "x": by_slug.get(slug) or {"slug": slug},
            "out": original,
        }
        try:
            exec(statement, namespace)  # noqa: S102 - the builder's own code, by design
        except Exception as exc:  # noqa: BLE001 - fail closed on any apply error
            return _fail(f"badge statement failed on {page.name}: {exc}")
        if namespace["out"] != original:
            page.write_text(namespace["out"], encoding="utf-8")
            changed += 1
    print(f"proof_badges: applied badge logic to {len(pages)} tool pages, {changed} changed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
