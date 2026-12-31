"""Split heavy list pages into static follow-on pages under about 300 KB.

Each follow-on page keeps its own canonical, rel=next/prev, and a slice of the
same lists. JSON-LD ItemList stays at 100 items or fewer. Content is moved, not
dropped. New URLs are added to the sitemap. Call this late in the build, after
the status dashboard and other list pages are final.
"""
from __future__ import annotations

import glob
import json
import os
import re
from pathlib import Path

BUDGET = 300_000
ITEM_CAP = 100
MIN_ITEMS = 16

ITEM_OPEN = re.compile(r"<(?P<tag>a|div|li|article|tr)\b(?P<attrs>[^>]*)>", re.I)
CARDISH = re.compile(r'\bclass="[^"]*\b(?:card|bt-row|ap-card)\b', re.I)


def _B():
    return "https://agentscouthq.com/"


def _trim_itemlists(html: str) -> str:
    def repl(m):
        raw = m.group(1)
        try:
            data = json.loads(raw)
        except Exception:
            return m.group(0)
        changed = False

        def walk(node):
            nonlocal changed
            if isinstance(node, dict):
                items = node.get("itemListElement")
                if node.get("@type") == "ItemList" and isinstance(items, list):
                    if len(items) > ITEM_CAP:
                        node["itemListElement"] = items[:ITEM_CAP]
                        items = node["itemListElement"]
                        changed = True
                    # Reachability schema checks require numberOfItems to equal the listed items.
                    if node.get("numberOfItems") != len(items):
                        node["numberOfItems"] = len(items)
                        changed = True
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(data)
        if not changed:
            return m.group(0)
        dumped = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
        return '<script type="application/ld+json">' + dumped + "</script>"

    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', repl, html, flags=re.S)


def _page_name(rel: str, n: int) -> str:
    if n <= 1:
        return rel
    if rel.endswith("/index.html"):
        return rel[: -len("index.html")] + f"page-{n}.html"
    if rel.endswith(".html"):
        return rel[:-5] + f"-page-{n}.html"
    return rel + f"-page-{n}.html"


def _canon(rel: str) -> str:
    B = _B()
    if rel.endswith("/index.html"):
        return B + rel[: -len("index.html")]
    if rel == "index.html":
        return B
    return B + rel


def _is_followon(rel: str) -> bool:
    return bool(re.search(r"(?:^|/)page-\d+\.html$", rel) or re.search(r"-page-\d+\.html$", rel))


def _element_end(html: str, start: int) -> int:
    m = ITEM_OPEN.match(html, start)
    if not m:
        return -1
    tag = m.group("tag").lower()
    if m.group(0).endswith("/>"):
        return m.end()
    depth = 1
    i = m.end()
    open_re = re.compile(rf"<{tag}\b", re.I)
    close_re = re.compile(rf"</{tag}\s*>", re.I)
    while depth:
        nxt_open = open_re.search(html, i)
        nxt_close = close_re.search(html, i)
        if not nxt_close:
            return -1
        if nxt_open and nxt_open.start() < nxt_close.start():
            depth += 1
            i = nxt_open.end()
        else:
            depth -= 1
            i = nxt_close.end()
    return i


def _card_pred(m) -> bool:
    if m.group("tag").lower() == "tr":
        return False
    return bool(CARDISH.search(m.group("attrs") or ""))


def _tbody_row_spans(html: str) -> list[tuple[int, int, list[tuple[int, int]]]]:
    """Each tbody's row spans, when the body is large."""
    out = []
    for m in re.finditer(r"<tbody\b[^>]*>", html, re.I):
        close = html.find("</tbody>", m.end())
        if close < 0:
            continue
        rows = []
        pos = m.end()
        while True:
            i = html.find("<tr", pos)
            if i < 0 or i >= close:
                break
            end = _element_end(html, i)
            if end < 0 or end > close:
                break
            rows.append((i, end))
            pos = end
        if len(rows) >= 8 and sum(b - a for a, b in rows) >= 40_000:
            out.append((rows[0][0], rows[-1][1], rows))
    return out


def _linkpile_spans(html: str) -> list[tuple[int, int, list[tuple[int, int]]]]:
    out = []
    for m in re.finditer(r'<ul class="linkpile">', html):
        close = html.find("</ul>", m.end())
        if close < 0:
            continue
        rows = []
        pos = m.end()
        while True:
            i = html.find("<li", pos)
            if i < 0 or i >= close:
                break
            end = _element_end(html, i)
            if end < 0 or end > close:
                break
            rows.append((i, end))
            pos = end
        if len(rows) >= 8 and sum(b - a for a, b in rows) >= 40_000:
            out.append((rows[0][0], rows[-1][1], rows))
    return out


def _card_spans(html: str) -> list[tuple[int, int, list[tuple[int, int]]]]:
    """Contiguous runs of card-like elements."""
    raw = []
    for m in ITEM_OPEN.finditer(html):
        if _card_pred(m):
            raw.append(m.start())
    starts = []
    cover = -1
    for start in raw:
        if start < cover:
            continue
        end = _element_end(html, start)
        if end < 0:
            continue
        starts.append(start)
        cover = end
    runs = []
    i = 0
    while i < len(starts):
        start = starts[i]
        end = _element_end(html, start)
        if end < 0:
            i += 1
            continue
        rows = [(start, end)]
        j = i + 1
        pos = end
        while j < len(starts):
            # Nested cards (a card inside a card) are not siblings.
            if starts[j] < pos:
                j += 1
                continue
            # Next card must be the next sibling, allowing only whitespace.
            gap = re.sub(r"<!--.*?-->", "", html[pos:starts[j]], flags=re.S)
            if gap.strip():
                break
            end2 = _element_end(html, starts[j])
            if end2 < 0:
                break
            rows.append((starts[j], end2))
            pos = end2
            j += 1
        if len(rows) >= 4 and sum(b - a for a, b in rows) >= 4_000:
            runs.append((rows[0][0], rows[-1][1], rows))
        i = j if j > i else i + 1
    return runs


def _alltools_spans(html: str) -> list[tuple[int, int, list[tuple[int, int]]]]:
    """The crawlable all-tools link paragraph on a category page."""
    out = []
    for m in re.finditer(r'<section class="alltools"[^>]*>', html):
        close = html.find("</section>", m.end())
        if close < 0:
            continue
        rows = []
        for link in re.finditer(r'<a\b[^>]*>.*?</a>(?:\s*·\s*)?', html[m.end():close], flags=re.S):
            rows.append((m.end() + link.start(), m.end() + link.end()))
        if len(rows) >= 8 and sum(b - a for a, b in rows) >= 40_000:
            out.append((rows[0][0], rows[-1][1], rows))
    return out


def _lists(html: str):
    found = []
    found.extend(_linkpile_spans(html))
    found.extend(_tbody_row_spans(html))
    found.extend(_card_spans(html))
    found.extend(_alltools_spans(html))
    # Drop a list that sits inside another kept list.
    found.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    kept = []
    for start, end, rows in found:
        if any(start >= a and end <= b for a, b, _ in kept):
            continue
        kept.append((start, end, rows))
    kept.sort(key=lambda x: x[0])
    return kept


def _base_without_items(html: str, lists) -> str:
    parts = []
    pos = 0
    for start, end, rows in lists:
        parts.append(html[pos:start])
        pos = end
    parts.append(html[pos:])
    return "".join(parts)


def _pack(lists, base_bytes: int) -> list[list[tuple[int, int]]]:
    """Assign (list_index, item_index) to pages under the byte budget."""
    flat = []
    for li, (_s, _e, rows) in enumerate(lists):
        for ii, (a, b) in enumerate(rows):
            flat.append((li, ii, b - a))
    if not flat:
        return [[]]
    room = max(24_000, BUDGET - base_bytes - 6_000)
    pages = []
    cur = []
    used = 0
    for li, ii, size in flat:
        if cur and used + size > room and len(cur) >= MIN_ITEMS:
            pages.append(cur)
            cur = []
            used = 0
        cur.append((li, ii))
        used += size
    if cur:
        if pages and len(cur) < MIN_ITEMS and len(pages[-1]) + len(cur) <= MIN_ITEMS * 3:
            # Keep a short tail with the previous page only when that page stays near budget.
            prev_bytes = sum(lists[li][2][ii][1] - lists[li][2][ii][0] for li, ii in pages[-1])
            tail_bytes = sum(lists[li][2][ii][1] - lists[li][2][ii][0] for li, ii in cur)
            if base_bytes + prev_bytes + tail_bytes <= BUDGET + 15_000:
                pages[-1].extend(cur)
            else:
                pages.append(cur)
        else:
            pages.append(cur)
    return pages or [[]]


def _render(html: str, lists, chosen: set[tuple[int, int]]) -> str:
    """Keep only the chosen items. Drop a list container that ends up empty."""
    # Rebuild from the end so earlier offsets stay valid.
    out = html
    for li in range(len(lists) - 1, -1, -1):
        start, end, rows = lists[li]
        kept = [out[a:b] for ii, (a, b) in enumerate(rows) if (li, ii) in chosen]
        if kept:
            out = out[:start] + "".join(kept) + out[end:]
            continue
        # Remove the empty list and a heading that only introduced it.
        cut_start = start
        cut_end = end
        # Include the immediate wrapper open/close when the slice was the inner items.
        before = out[:start]
        after = out[end:]
        wrap_open = re.search(r"(<(?:ul|ol|div|tbody|p)\b[^>]*>)\s*$", before)
        wrap_close = re.match(r"\s*(</(?:ul|ol|div|tbody|p)>)", after)
        if wrap_open and wrap_close:
            cut_start = wrap_open.start()
            cut_end = end + wrap_close.end()
            before = out[:cut_start]
        h2 = before.rfind("<h2")
        if h2 >= 0 and re.fullmatch(r"\s*", before[before.find("</h2>", h2) + 5 :] if "</h2>" in before[h2:] else "x"):
            cut_start = h2
        out = out[:cut_start] + out[cut_end:]
    return out


def _set_page_meta(html: str, series: str, page: int, total: int) -> str:
    rel = _page_name(series, page)
    url = _canon(rel)
    if re.search(r'<link rel="canonical" href="[^"]*">', html):
        html = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', html, count=1)
    else:
        html = html.replace("</head>", f'<link rel="canonical" href="{url}"></head>', 1)
    html = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', html, count=1)
    html = re.sub(r'\s*<link rel="(?:next|prev)" href="[^"]*">', "", html)

    def fix_ld(m):
        raw = m.group(1)
        try:
            data = json.loads(raw)
        except Exception:
            return m.group(0)
        changed = False

        def walk(node):
            nonlocal changed
            if isinstance(node, dict):
                if node.get("@type") in ("CollectionPage", "WebPage", "Dataset") and isinstance(node.get("url"), str) and node["url"] != url:
                    node["url"] = url
                    changed = True
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(data)
        if not changed:
            return m.group(0)
        dumped = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
        return '<script type="application/ld+json">' + dumped + "</script>"

    html = re.sub(r'<script type="application/ld\+json">(.*?)</script>', fix_ld, html, flags=re.S)
    extra = ""
    if page > 1:
        extra += f'<link rel="prev" href="{Path(_page_name(series, page - 1)).name}">'
    if page < total:
        extra += f'<link rel="next" href="{Path(_page_name(series, page + 1)).name}">'
    if extra:
        html = html.replace("</head>", extra + "</head>", 1)
    if page > 1:
        html = _stamp_title(html, page)
    html = re.sub(r'<nav class="list-pager".*?</nav>\s*(?:<nav class="list-pager-all".*?</nav>)?', "", html, flags=re.S)
    html = re.sub(r'<nav class="pager" aria-label="List pages">.*?</nav>', "", html, flags=re.S)
    # Client pagination would rebuild this list in place and hide the follow-on pages.
    # pagination.js leaves a split list alone when the static list pager is present.
    pager = _pager(series, page, total)
    if pager:
        if "</main>" in html:
            html = html.replace("</main>", pager + "</main>", 1)
        else:
            html = html.replace("</body>", pager + "</body>", 1)
    return html


def _stamp_title(html: str, page: int) -> str:
    def repl(m):
        title = re.sub(r"\s+", " ", m.group(1)).strip()
        if re.search(rf"\bPage {page}\b", title):
            return f"<title>{title}</title>"
        brand = " · AgentScout"
        extra = f" · Page {page}"
        if title.endswith(brand):
            base = title[: -len(brand)]
            room = 60 - len(brand) - len(extra)
            if len(base) > max(12, room):
                base = base[: max(12, room)].rsplit(" ", 1)[0]
            return f"<title>{base}{extra}{brand}</title>"
        return f"<title>{title}{extra}</title>"

    return re.sub(r"<title>(.*?)</title>", repl, html, count=1, flags=re.S)


def _page_window(page: int, total: int) -> list[int | str]:
    if total <= 7:
        return list(range(1, total + 1))
    shown = {1, total, page - 1, page, page + 1}
    if page <= 3:
        shown.update((2, 3, 4))
    if page >= total - 2:
        shown.update((total - 1, total - 2, total - 3))
    nums = sorted(n for n in shown if 1 <= n <= total)
    out: list[int | str] = []
    for i, n in enumerate(nums):
        if i:
            prev = nums[i - 1]
            if n - prev == 2:
                out.append(prev + 1)
            elif n - prev > 2:
                out.append("…")
        out.append(n)
    return out


def _pager(series: str, page: int, total: int) -> str:
    if total <= 1:
        return ""
    prev_svg = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>'
    next_svg = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 18l6-6-6-6"/></svg>'
    if page > 1:
        prev = (
            f'<a class="btn pg-step pg-arrow" rel="prev" href="{Path(_page_name(series, page - 1)).name}" '
            f'aria-label="Previous page">{prev_svg}</a>'
        )
    else:
        prev = f'<span class="btn pg-step pg-arrow" aria-disabled="true" aria-label="Previous page">{prev_svg}</span>'
    if page < total:
        nxt = (
            f'<a class="btn pg-step pg-arrow" rel="next" href="{Path(_page_name(series, page + 1)).name}" '
            f'aria-label="Next page">{next_svg}</a>'
        )
    else:
        nxt = f'<span class="btn pg-step pg-arrow" aria-disabled="true" aria-label="Next page">{next_svg}</span>'
    items = []
    for item in _page_window(page, total):
        if item == "…":
            items.append('<li><span class="pg-gap">…</span></li>')
        elif item == page:
            items.append(f'<li><span class="btn pg-n" aria-current="page">{item}</span></li>')
        else:
            href = Path(_page_name(series, int(item))).name
            items.append(f'<li><a class="btn pg-n" href="{href}">{item}</a></li>')
    hrefs = [Path(_page_name(series, n)).name for n in range(1, total + 1)]
    jump = (
        '<form class="pg-jump" novalidate>'
        '<label for="pg-in-list">Go to page</label>'
        f'<input id="pg-in-list" type="number" inputmode="numeric" min="1" max="{total}" step="1" placeholder="Page">'
        '<button class="btn" type="submit">Go</button>'
        "</form>"
        "<script>(function(){var f=document.currentScript.previousElementSibling;if(!f)return;"
        f"var h={hrefs!r};"
        "f.addEventListener('submit',function(e){e.preventDefault();var n=parseInt(f.querySelector('input').value,10);"
        "if(n>=1&&n<=h.length)location.href=h[n-1];});})();</script>"
    )
    return (
        '<nav class="pager" aria-label="List pages">'
        '<div class="pg-row">' + prev + '<ul class="pg-nums">' + "".join(items) + "</ul>" + nxt + "</div>"
        + jump
        + "</nav>"
    )


def split_html(html: str, rel: str) -> list[tuple[str, str]]:
    html = _trim_itemlists(html)
    if len(html.encode("utf-8")) <= BUDGET:
        return [(rel, html)]
    lists = _lists(html)
    if not lists:
        return [(rel, html)]
    base = _base_without_items(html, lists)
    pages = _pack(lists, len(base.encode("utf-8")))
    if len(pages) <= 1:
        return [(rel, html)]
    total = len(pages)
    out = []
    for i, chosen in enumerate(pages, 1):
        body = _render(html, lists, set(chosen))
        body = _set_page_meta(body, rel, i, total)
        out.append((_page_name(rel, i), body))
    # If a rendered page is still over budget, split that page again only when
    # a large list remains. One extra pass is enough for these templates.
    if any(len(body.encode("utf-8")) > BUDGET + 20_000 for _, body in out):
        rebuilt = []
        for prel, body in out:
            if len(body.encode("utf-8")) <= BUDGET + 20_000:
                rebuilt.append(body)
                continue
            more = split_html(body, prel)
            rebuilt.extend(h for _, h in more)
        total = len(rebuilt)
        out = [(_page_name(rel, i), _set_page_meta(body, rel, i, total)) for i, body in enumerate(rebuilt, 1)]
    return out


def _followon_glob(series: str) -> list[str]:
    if series.endswith("/index.html"):
        return sorted(glob.glob(str(Path(series).parent / "page-*.html")))
    return sorted(glob.glob(series[:-5] + "-page-*.html"))


def _sitemap_sync(keep: list[str], drop: list[str]) -> None:
    import build_extras as X

    if not Path("sitemap.xml").exists():
        return
    entries = dict(X.sitemap_read_union())
    today = __import__("pacific").today().isoformat()
    added = removed = 0
    for rel in keep:
        loc = _canon(rel)
        if loc not in entries:
            entries[loc] = today
            added += 1
    for rel in drop:
        loc = _canon(rel)
        if loc in entries:
            del entries[loc]
            removed += 1
    # A later split can produce fewer follow-on pages. Drop sitemap rows
    # whose files are gone, even if this run did not delete them.
    for loc in list(entries):
        rel = loc.replace("https://agentscouthq.com/", "")
        if not rel or rel.endswith("/"):
            continue
        name = rel.rsplit("/", 1)[-1]
        if ("-page-" in name or name.startswith("page-")) and not Path(rel).is_file():
            del entries[loc]
            removed += 1
    if not added and not removed:
        return
    rows = sorted(entries.items())
    body = X._sitemap_urlset_head() + "".join(X._sitemap_url_row(loc, lm) for loc, lm in rows) + "</urlset>\n"
    if X.sitemap_is_index():
        by = {}
        for loc, lm in rows:
            by.setdefault(X.sitemap_section_for_url(loc), []).append((loc, lm))
        for name, sec in by.items():
            Path(name).write_text(
                X._sitemap_urlset_head() + "".join(X._sitemap_url_row(loc, lm) for loc, lm in sec) + "</urlset>\n",
                encoding="utf-8",
            )
        X.split_sitemap_index()
    else:
        Path("sitemap.xml").write_text(body, encoding="utf-8")
    print(f"page split: sitemap +{added} -{removed}")


def _published_html():
    skip = {"pagefind", "preview", "node_modules", "docs", "reports", ".git", "notes"}
    for dirpath, dirnames, filenames in os.walk("."):
        dirnames[:] = [d for d in dirnames if d not in skip and not d.startswith(".")]
        for name in filenames:
            if name.endswith(".html"):
                rel = os.path.relpath(os.path.join(dirpath, name), ".").replace("\\", "/")
                if rel.startswith("tools/") or rel.startswith("leaderboard/"):
                    continue
                yield rel


def run() -> None:
    written = []
    dropped = []
    for rel in sorted(_published_html()):
        if _is_followon(rel):
            continue
        path = Path(rel)
        try:
            html = path.read_text(encoding="utf-8")
        except OSError:
            continue
        trimmed = _trim_itemlists(html)
        if trimmed != html:
            path.write_text(trimmed, encoding="utf-8")
            html = trimmed
        if len(html.encode("utf-8")) <= BUDGET:
            stale = [p.replace("\\", "/") for p in _followon_glob(rel)]
            for old in stale:
                if not _is_followon(old):
                    continue
                # Keep a real follow-on page that is already published. A hub that
                # later fits the budget must not delete those indexed URLs.
                try:
                    existing = Path(old).read_text(encoding="utf-8")
                except OSError:
                    existing = ""
                if existing and 'http-equiv="refresh"' not in existing[:3000] and "This page has moved" not in existing:
                    written.append(old)
                    continue
                os.remove(old)
                dropped.append(old)
            continue
        pages = split_html(html, rel)
        keep = []
        for out_rel, body in pages:
            Path(out_rel).parent.mkdir(parents=True, exist_ok=True)
            Path(out_rel).write_text(body, encoding="utf-8")
            keep.append(out_rel)
            written.append(out_rel)
        for old in _followon_glob(rel):
            old = old.replace("\\", "/")
            if old not in keep and _is_followon(old):
                os.remove(old)
                dropped.append(old)
        sizes = [os.path.getsize(p) for p, _ in pages]
        print(f"page split: {rel} -> {len(pages)} pages, max {max(sizes)} bytes")
    _sitemap_sync(written, dropped)
    left = []
    for rel in _published_html():
        try:
            size = os.path.getsize(rel)
        except OSError:
            continue
        if size > BUDGET + 20_000:
            left.append((size, rel))
    for size, rel in sorted(left, reverse=True)[:30]:
        print(f"page split: still over budget {size} {rel}")


if __name__ == "__main__":
    run()
