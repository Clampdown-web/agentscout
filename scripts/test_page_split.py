#!/usr/bin/env python3
"""Heavy list pages stay under about 300 KB, with self-canonical follow-on pages."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import build_page_split as S

BUDGET = 320_000  # about 300 KB, with a small allowance for pager chrome


def test_split_preserves_rows_and_sets_canonical():
    html = (
        "<html><head><title>Pricing · AgentScout</title>"
        '<link rel="canonical" href="https://agentscouthq.com/mcp/pricing.html">'
        '<meta property="og:url" content="https://agentscouthq.com/mcp/pricing.html">'
        "</head><body><main><table><tbody>"
        + "".join(f"<tr><td>row-{i}-{'x'*900}</td></tr>" for i in range(400))
        + "</tbody></table></main></body></html>"
    )
    pages = S.split_html(html, "mcp/pricing.html")
    assert len(pages) > 1, "expected the long table to split"
    seen = []
    for rel, body in pages:
        assert f'rel="canonical" href="{S._canon(rel)}"' in body
        rows = re.findall(r"row-(\d+)-", body)
        seen.extend(rows)
        assert len(body.encode()) <= BUDGET or len(pages) == 1
    assert seen == [str(i) for i in range(400)]
    assert 'rel="next"' in pages[0][1]
    assert 'rel="prev"' in pages[1][1]
    assert 'class="pager"' in pages[0][1]
    assert "Go to page" in pages[0][1]
    assert 'aria-label="Previous page"' in pages[0][1]
    assert 'aria-label="Next page"' in pages[0][1]


def test_built_heavy_pages_are_split():
    heavy = []
    for path in ROOT.rglob("*.html"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.split("/", 1)[0] in {"pagefind", "preview", "tools", "node_modules"}:
            continue
        size = path.stat().st_size
        if size > 500_000:
            heavy.append((size, rel))
    assert not heavy, "pages still over 500 KB: " + ", ".join(f"{s} {r}" for s, r in heavy[:8])
    # Follow-on pages that exist must be self-canonical and linked from page 1.
    for path in list(ROOT.glob("tasks/*-page-2.html"))[:3] + list(ROOT.glob("mcp/pricing-page-2.html")):
        body = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT).as_posix()
        assert f'rel="canonical" href="https://agentscouthq.com/{rel}"' in body
        assert 'rel="prev"' in body


if __name__ == "__main__":
    test_split_preserves_rows_and_sets_canonical()
    if "--built" in sys.argv and (ROOT / "sitemap.xml").exists():
        test_built_heavy_pages_are_split()
    print("page split ok")
