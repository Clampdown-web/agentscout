#!/usr/bin/env python3
"""Real dates only (SEO recovery step 1, Dec 2 2026).

A page's visible "Updated" line, its JSON-LD dateModified and its sitemap lastmod must be the day its content last changed,
never the build date or the daily link-check date. Run: python3 scripts/test_real_dates.py (no build needed)."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.argv[0] = "scripts/test_real_dates.py"
import build_lastmod as L


def test_hash_ignores_chrome_and_date_stamps():
    page = ('<head><title>x</title></head><nav>Menu A</nav><main data-pagefind-body><h1>Hello</h1>'
            '<p class="updated">Updated <time datetime="2026-12-01">December 1, 2026</time></p>'
            '<p>Link checked 2026-12-01</p><p>Body text.</p></main><footer>Footer A 2026-12-01</footer>')
    same = (page.replace("Menu A", "Menu B, new row").replace("Footer A", "Footer B")
            .replace("2026-12-01", "2026-12-02").replace("December 1, 2026", "December 2, 2026"))
    assert L._hash_text(page) == L._hash_text(same), "menu/footer edits and date stamps must not re-date a page"
    assert L._hash_text(page) != L._hash_text(page.replace("Body text.", "New body text.")), "a content edit must re-date it"


def test_bookkeeping_fields_are_not_content():
    assert {"copy_source", "copy_reviewed", "verified"} <= L.TOOL_VOLATILE


def test_built_tree_dates_match():
    st = json.loads((ROOT / "data" / "lastmod.json").read_text())["__tools__"]
    sm = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]*)</lastmod>", "".join((ROOT / n).read_text() for n in sorted(__import__("glob").glob("sitemap-*.xml", root_dir=ROOT)) if n not in ("sitemap-core.xml", "sitemap-priority.xml"))))
    core = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]*)</lastmod>", (ROOT / "sitemap-core.xml").read_text()))
    bad = [u for u, d in core.items() if sm.get(u) != d]
    assert not bad, f"sitemap-core lastmod differs from sitemap.xml: {bad[:5]}"
    checked = 0
    for u, d in sm.items():
        m = re.match(r"https://agentscouthq\.com/tools/([a-z0-9-]+)\.html$", u)
        if not m or m.group(1) not in st:
            continue
        assert d == st[m.group(1)][1], f"{u}: sitemap lastmod {d} != listing date {st[m.group(1)][1]}"
        html = (ROOT / "tools" / f"{m.group(1)}.html").read_text(encoding="utf-8", errors="ignore")
        up = re.search(r'<p class="updated">Updated <time datetime="([^"]+)"', html)
        dm = re.search(r'"@type": "WebPage"[^{}]*?"dateModified": "([^"]+)"', html)
        assert up and up.group(1) == d, f"{u}: visible Updated {up and up.group(1)} != {d}"
        assert dm and dm.group(1) == d, f"{u}: dateModified {dm and dm.group(1)} != {d}"
        checked += 1
    assert checked > 100, f"only {checked} tool pages checked"
    lists = 0
    for u, d in sm.items():
        m = re.match(r"https://agentscouthq\.com/((?:best|tasks|s|categories)/[a-z0-9-]+)\.html$", u)
        if not m:
            continue
        html = (ROOT / f"{m.group(1)}.html").read_text(encoding="utf-8", errors="ignore")
        up = re.search(r'<p class="updated">Updated <time datetime="([^"]+)"', html)
        if up:
            assert up.group(1) == d, f"{u}: visible Updated {up.group(1)} != sitemap lastmod {d}"
            lists += 1
    assert lists > 50, f"only {lists} list pages checked"
    assert max(sm.values()) <= L._today(), "a sitemap lastmod is in the future"
    return checked


if __name__ == "__main__":
    test_hash_ignores_chrome_and_date_stamps()
    test_bookkeeping_fields_are_not_content()
    n = test_built_tree_dates_match()
    print(f"real dates ok: {n} indexable tool pages and the list pages with an Updated line match the sitemap and core sitemap")
