#!/usr/bin/env python3
"""Directory listing pages use the CorpusIQ look: dark, indigo, no neon.

Owner rules, 2 Dec 2026:
  * A directory listing page (tools/<slug>.html) never carries neon package-card markup.
    Neon package cards belong to store products only (Whop, Gumroad, Stripe, the Bot Store).
    The site nav pill class (npill) is shared chrome on every page and is not a package card.
  * Kagi Search (data/protected_catalog_only.json) stays catalog-only and noindex. It is never
    promoted, and a protected row that is indexable or listed in sitemap.xml fails.

pr_failures() runs inside pr_check.py. `python3 scripts/guardrails/listing_template.py` scans the
working tree (all tools/*.html, or the paths given) and exits 1 on a problem.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTECTED_FILE = "data/protected_catalog_only.json"
TOOL_PAGE = re.compile(r"^tools/[^/]+\.html$")

# Neon package cards: class tokens for the neon colour classes and the pkg-* package card parts.
NEON_CLASS = re.compile(
    r"""class\s*=\s*["'][^"']*(?<![\w-])(?:neon(?:[-_][\w-]*)?|pkg-(?:card|grid|cta[\w-]*|vip|fast|featured|chip|pill[\w-]*|amt|list|trust|xmoney)|package-card)(?![\w])""",
    re.I,
)
STYLESHEET = re.compile(r"""<link[^>]+href=["']\.\./styles\.css[^"']*["']""", re.I)
ROBOTS_NOINDEX = re.compile(r"""<meta[^>]+name=["']robots["'][^>]+content=["'][^"']*noindex""", re.I)


def neon_problem(document: str, path: str) -> str | None:
    match = NEON_CLASS.search(document or "")
    if not match:
        return None
    return (
        f"{path} is a directory listing page but carries neon package-card markup "
        f"({match.group(0)[:80]}). Listing pages use the CorpusIQ look (dark, indigo, no neon); "
        "neon cards are for store products only."
    )


REDIRECT_STUB = re.compile(r"""<meta[^>]+http-equiv=["']refresh["']""", re.I)


def stylesheet_problem(document: str, path: str) -> str | None:
    if STYLESHEET.search(document or "") or REDIRECT_STUB.search(document or ""):
        return None  # a "Moved" redirect stub has no layout, so it has no stylesheet either
    return f"{path} does not load ../styles.css, so it is not on the shared CorpusIQ listing template."


def protected_slugs(text: str | None) -> list[str]:
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return []
    return [s for s in (data.get("slugs") or []) if isinstance(s, str)]


def protected_failures(slugs: list[str], tools_text: str | None, page_for, listed) -> list[str]:
    """page_for(slug) -> html or None; listed(slug) -> True when sitemap.xml lists tools/<slug>.html."""
    out: list[str] = []
    if not slugs:
        return out
    try:
        rows = {r.get("slug"): r for r in json.loads(tools_text or "[]") if isinstance(r, dict)}
    except ValueError:
        rows = {}
    for slug in slugs:
        row = rows.get(slug)
        if row is None:
            continue  # row removed from the catalog; nothing to protect
        if not row.get("catalog_only"):
            out.append(f"{slug} is on the protected catalog-only list but its tools.json row is not catalog_only.")
        html = page_for(slug)
        if html is not None and not ROBOTS_NOINDEX.search(html):
            out.append(f"tools/{slug}.html is on the protected catalog-only list but is indexable (no noindex).")
        if listed(slug):
            out.append(f"tools/{slug}.html is on the protected catalog-only list but sitemap.xml lists it.")
    return out


def pr_failures(repo, rows, head, blob, head_locs) -> list[str]:
    failures: list[str] = []
    for status, path in rows:
        if status == "D" or not TOOL_PAGE.match(path):
            continue
        document = blob(repo, head, path)
        if not document:
            continue
        problem = neon_problem(document, path)
        if problem:
            failures.append(problem)
    slugs = protected_slugs(blob(repo, head, PROTECTED_FILE))
    if slugs:
        locs = {re.sub(r"^http://", "https://", k).rstrip("/") for k in head_locs}
        failures.extend(
            protected_failures(
                slugs,
                blob(repo, head, "tools.json"),
                lambda s: blob(repo, head, f"tools/{s}.html"),
                lambda s: f"https://agentscouthq.com/tools/{s}.html" in locs,
            )
        )
    return failures


def tree_problems(root: Path, paths: list[str] | None = None) -> list[str]:
    bad: list[str] = []
    files = [root / p for p in paths] if paths else sorted((root / "tools").glob("*.html"))
    for f in files:
        rel = f.relative_to(root).as_posix() if f.is_absolute() else f.as_posix()
        if not TOOL_PAGE.match(rel) or not f.is_file():
            continue
        doc = f.read_text(encoding="utf-8", errors="ignore")
        for problem in (neon_problem(doc, rel), stylesheet_problem(doc, rel)):
            if problem:
                bad.append(problem)
    pf = root / PROTECTED_FILE
    if pf.is_file():
        sitemap = (root / "sitemap.xml").read_text(encoding="utf-8", errors="ignore") if (root / "sitemap.xml").is_file() else ""
        def page_for(slug):
            p = root / "tools" / f"{slug}.html"
            return p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else None
        bad.extend(
            protected_failures(
                protected_slugs(pf.read_text(encoding="utf-8")),
                (root / "tools.json").read_text(encoding="utf-8"),
                page_for,
                lambda s: f"/tools/{s}.html</loc>" in sitemap,
            )
        )
    return bad


def main(argv: list[str]) -> int:
    bad = tree_problems(ROOT, argv or None)
    print(f"listing template (CorpusIQ look, no neon, protected catalog-only): {len(bad)} problems")
    for item in bad[:40]:
        print(" -", item)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
