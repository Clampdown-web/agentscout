#!/usr/bin/env python3
"""Rewrite only the three heavy non-category list pages, plus subtask pages whose ItemList exceeds 100.

Does not run build_site.py. Keeps each page's current title, meta, nav, footer, and post-build inserts.
"""
from __future__ import annotations

import atexit
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import build_extras  # noqa: E402
import build_tasks  # noqa: E402

atexit.unregister(build_extras._apply_featured)
try:
    atexit.unregister(build_extras._pf_last)
except Exception:
    pass

TARGETS = (
    "free-tools.html",
    "tasks/connecting-tools-mcp.html",
    "tasks/writing-code.html",
)
TASK_SLUGS = ("connecting-tools-mcp", "writing-code")


def _itemlist_len(html: str) -> int:
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script\b[^>]*>', html, re.S):
        try:
            data = json.loads(raw)
        except Exception:
            continue
        nodes = data.get("@graph") if isinstance(data, dict) else None
        if not isinstance(nodes, list):
            nodes = [data]
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "ItemList":
                return len(node.get("itemListElement") or [])
    return 0


def _copy_tag(old: str, new: str, pattern: str) -> str:
    src = re.search(pattern, old, re.S)
    if not src:
        return new
    if re.search(pattern, new, re.S):
        return re.sub(pattern, src.group(0), new, count=1, flags=re.S)
    return new


def _extract(html: str, pattern: str) -> str:
    m = re.search(pattern, html, re.S)
    return m.group(0) if m else ""


def cap_itemlist_file(path: str) -> None:
    html = Path(path).read_text(encoding="utf-8")

    def repl(match):
        raw = match.group(1)
        try:
            data = json.loads(raw)
        except Exception:
            return match.group(0)
        nodes = data.get("@graph") if isinstance(data, dict) else None
        if not isinstance(nodes, list):
            return match.group(0)
        changed = False
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "ItemList":
                items = node.get("itemListElement") or []
                if len(items) > build_extras.SLIM_ITEMLIST:
                    node["itemListElement"] = items[: build_extras.SLIM_ITEMLIST]
                    changed = True
        if not changed:
            return match.group(0)
        return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"

    Path(path).write_text(re.sub(r'<script type="application/ld\+json">(.*?)</script\b[^>]*>', repl, html, flags=re.S), encoding="utf-8")


def merge_chrome(old: str, new: str, path: str) -> str:
    """Keep the live chrome and SEO tags; take the slim main listing from the generator."""
    new = _copy_tag(old, new, r"<title>.*?</title>")
    new = _copy_tag(old, new, r'<meta name="description" content="[^"]*">')
    new = _copy_tag(old, new, r'<meta property="og:title" content="[^"]*">')
    new = _copy_tag(old, new, r'<meta property="og:description" content="[^"]*">')
    new = _copy_tag(old, new, r'<meta name="twitter:title" content="[^"]*">')
    new = _copy_tag(old, new, r'<meta name="twitter:description" content="[^"]*">')
    new = _copy_tag(old, new, r'<link rel="canonical" href="[^"]*">')

    old_main = re.search(r"<main\b[^>]*>.*?</main>", old, re.S)
    new_main = re.search(r"<main\b[^>]*>.*?</main>", new, re.S)
    if not old_main or not new_main:
        raise SystemExit(f"{path}: missing <main>")

    main = new_main.group(0)
    if 'data-pagefind-body' not in main[:80]:
        main = main.replace("<main", '<main class="wrap" data-pagefind-body', 1) if 'class="wrap"' not in main[:40] else main.replace("<main ", '<main data-pagefind-body ', 1)
        if 'data-pagefind-body' not in main[:120]:
            main = re.sub(r"<main\b", '<main data-pagefind-body', main, count=1)
    main = re.sub(r'(<h1\b)(?![^>]*data-pagefind-weight)', r'\1 data-pagefind-weight="10"', main, count=1)

    retry = _extract(old, r'<script id="fx-retry">.*?</script\b[^>]*>')
    if retry and 'id="fx-retry"' not in main:
        main = re.sub(r"(<main\b[^>]*>)", r"\1" + retry, main, count=1)

    share = _extract(old, r'<div class="shareacts\b.*?</div>')
    if share and "shareacts" not in main:
        main = re.sub(r"(</h1>)", r"\1" + share, main, count=1, flags=re.S)

    quality = _extract(old, r"<!--quality-guide-->.*?<!--/quality-guide-->")
    if quality and "quality-guide" not in main:
        if re.search(r'<p class="lede"[^>]*>.*?</p>', main, re.S):
            main = re.sub(r'(<p class="lede"[^>]*>.*?</p>)', r"\1" + quality, main, count=1, flags=re.S)
        else:
            main = main.replace("</h1>", "</h1>" + quality, 1)

    for marker in ("fthubbest", "ftroles"):
        block = _extract(old, rf"<!--xl:{marker}-->.*?<!--/xl:{marker}-->")
        if block and f"xl:{marker}" not in main:
            anchor = '<h2 style="font-size:18px;margin:24px 0 4px">Featured: free from AgentScout</h2>'
            if anchor in main:
                main = main.replace(anchor, block + anchor, 1)

    pfm = _extract(old, r'<span id="pfm" hidden>.*?</span>')
    if pfm and 'id="pfm"' not in main:
        main = main.replace("</main>", pfm + "</main>", 1)

    # Keep the old document chrome (head extras, nav, footer, scripts) and swap in the slim main.
    # Preserve the live <main> tag so pagefind attributes stay in their original order.
    old_open = re.match(r"<main\b[^>]*>", old_main.group(0)).group(0)
    main = re.sub(r"<main\b[^>]*>", old_open, main, count=1)
    merged = old[: old_main.start()] + main + old[old_main.end() :]

    # Replace the CollectionPage JSON-LD graph with the generator's capped ItemList, then restore FAQ extras.
    new_ld = None
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script\b[^>]*>', new, re.S):
        try:
            data = json.loads(raw)
        except Exception:
            continue
        nodes = data.get("@graph") if isinstance(data, dict) else None
        if isinstance(nodes, list) and any(isinstance(n, dict) and n.get("@type") == "ItemList" for n in nodes):
            new_ld = data
            break
    if new_ld is None:
        raise SystemExit(f"{path}: generator wrote no ItemList")

    def repl_ld(match):
        raw = match.group(1)
        try:
            data = json.loads(raw)
        except Exception:
            return match.group(0)
        nodes = data.get("@graph") if isinstance(data, dict) else None
        if not isinstance(nodes, list):
            return match.group(0)
        if not any(isinstance(n, dict) and n.get("@type") == "ItemList" for n in nodes):
            return match.group(0)
        # Keep Article / extra nodes the live page already carries.
        extras = [n for n in nodes if isinstance(n, dict) and n.get("@type") not in {x.get("@type") for x in new_ld.get("@graph", []) if isinstance(x, dict)}]
        graph = list(new_ld.get("@graph") or [])
        # Prefer live CollectionPage name/description when SEO trimmed them.
        live_coll = next((n for n in nodes if isinstance(n, dict) and n.get("@type") == "CollectionPage"), None)
        if live_coll:
            for n in graph:
                if isinstance(n, dict) and n.get("@type") == "CollectionPage":
                    for key in ("name", "description"):
                        if live_coll.get(key):
                            n[key] = live_coll[key]
        graph.extend(extras)
        payload = dict(new_ld)
        payload["@graph"] = graph
        return '<script type="application/ld+json">' + json.dumps(payload, ensure_ascii=False).replace("</", "<\\/") + "</script>"

    merged = re.sub(r'<script type="application/ld\+json">(.*?)</script\b[^>]*>', repl_ld, merged, flags=re.S)

    faq = _extract(old, r'<script type="application/ld\+json" data-quality-faq>.*?</script\b[^>]*>')
    if faq and "data-quality-faq" not in merged:
        merged = merged.replace("</head>", faq + "</head>", 1)

    merged = build_tasks.burst_link_piles(merged)
    return merged


def finish_page(path: str, tools: list) -> None:
    html = Path(path).read_text(encoding="utf-8")
    bys = {x["slug"]: x for x in tools}
    html, _n = __import__("build_listlogos").apply(html, bys)
    html = html.replace(build_extras.ONERR, " data-rt")
    html = build_tasks.ensure_shared_scripts(path, html, "../" * path.count("/"))
    html = __import__("build_share").apply(path, html, "../" * path.count("/"), build_tasks.ASSET_V)
    html = __import__("ga4").apply(html, path)
    html = __import__("ahrefs").apply(html, path)
    Path(path).write_text(html, encoding="utf-8")


def main() -> int:
    tools = json.loads(Path("tools.json").read_text(encoding="utf-8"))
    old = {path: Path(path).read_text(encoding="utf-8") for path in TARGETS}
    # Subtask pages only need a capped ItemList. Leave their cards and chrome untouched.
    subs = []
    mapping = build_tasks.mapping(tools)
    subp = build_tasks.build_subtasks.subpages(mapping, tools, build_tasks._existing_sets())
    for slug, *_rest in subp:
        path = Path(f"tasks/{slug}.html")
        if path.exists() and _itemlist_len(path.read_text(encoding="utf-8")) > build_extras.SLIM_ITEMLIST:
            subs.append(slug)
            cap_itemlist_file(str(path))

    build_tasks.write_selected(tools, TASK_SLUGS, sub_slugs=None)
    build_extras.free_tools(tools, patch_vision=False)

    written = list(TARGETS)
    for path in written:
        new = Path(path).read_text(encoding="utf-8")
        merged = merge_chrome(old[path], new, path)
        Path(path).write_text(merged, encoding="utf-8")
        finish_page(path, tools)
        size = Path(path).stat().st_size
        print(f"regen {path}: {size} bytes, ItemList {_itemlist_len(Path(path).read_text(encoding='utf-8'))}")
    print("subtask pages capped:", ", ".join(subs) or "(none)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
