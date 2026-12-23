#!/usr/bin/env python3
"""Stamp Product / Article / ItemList JSON-LD onto already built HTML.

A full build_site.py run calls the network and rewrites unrelated pages.
This script applies the same helpers the generators now call, so committed
HTML matches the next rebuild without that churn.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import build_machine_schema as schema  # noqa: E402


def _tools():
    rows = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
    return {row["slug"]: row for row in rows if row.get("slug")}


def git_first_day(path):
    try:
        out = subprocess.run(
            ["git", "log", "--diff-filter=A", "--follow", "--format=%as", "--", str(path)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=20,
        ).stdout.strip().splitlines()
    except Exception:
        return ""
    return out[-1] if out else ""


def stamp_article_dates(html, published=None, modified=None):
    changed = False

    def mutate(data):
        nonlocal changed
        nodes = data.get("@graph") if isinstance(data, dict) else None
        if not isinstance(nodes, list):
            return data, False
        did = False
        page_modified = modified
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") in ("WebPage", "CollectionPage") and node.get("dateModified"):
                page_modified = page_modified or node["dateModified"]
        for node in nodes:
            if not isinstance(node, dict) or node.get("@type") != "Article":
                continue
            if published and node.get("datePublished") != published:
                node["datePublished"] = published
                did = True
            if page_modified and node.get("dateModified") != page_modified:
                node["dateModified"] = page_modified
                did = True
        changed = did or changed
        return data, did

    out, _ = schema.patch_html_graph(html, mutate)
    return out, changed


def stamp_article_image(html):
    image = schema._image_from_html(html)
    if not image:
        return html, False
    changed = False

    def mutate(data):
        nonlocal changed
        nodes = data.get("@graph") if isinstance(data, dict) else None
        if not isinstance(nodes, list):
            return data, False
        did = False
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "Article" and node.get("image") != image:
                node["image"] = image
                did = True
        changed = did or changed
        return data, did

    out, _ = schema.patch_html_graph(html, mutate)
    return out, changed


def main():
    tools = _tools()
    counts = {"tools": 0, "tasks": 0, "guides": 0, "images": 0}

    for path in sorted((ROOT / "tools").glob("*.html")):
        tool = tools.get(path.stem)
        if not tool:
            continue
        html = path.read_text(encoding="utf-8")
        if '"@type": "WebPage"' not in html and '"@type":"WebPage"' not in html:
            continue
        html2, changed = schema.apply_tool_page(html, tool)
        html3, date_changed = stamp_article_dates(html2, tool.get("added"), None)
        html4, img_changed = stamp_article_image(html3)
        if changed or date_changed or img_changed:
            path.write_text(html4, encoding="utf-8")
            counts["tools"] += 1
            if img_changed:
                counts["images"] += 1

    for path in sorted((ROOT / "tasks").glob("*.html")):
        if path.name == "index.html":
            continue
        html = path.read_text(encoding="utf-8")
        if "CollectionPage" not in html:
            continue
        canon = f"https://agentscouthq.com/tasks/{path.name}"
        html2, changed = schema.apply_task_page(html, canon)
        html3, date_changed = stamp_article_dates(html2, git_first_day(path.relative_to(ROOT)), None)
        html4, img_changed = stamp_article_image(html3)
        if changed or date_changed or img_changed:
            path.write_text(html4, encoding="utf-8")
            counts["tasks"] += 1

    guide = ROOT / "guides" / "how-to-automate-workflows-with-ai-agents.html"
    html = guide.read_text(encoding="utf-8")
    html2, changed = schema.apply_guide_article(
        html,
        "How to automate workflows with AI agents",
        "How to automate workflows with AI agents: choose the tool type, keep a person on irreversible steps, and test on real past cases.",
        "https://agentscouthq.com/guides/how-to-automate-workflows-with-ai-agents.html",
        "2026-11-16",
        "2026-11-16",
    )
    html3, date_changed = stamp_article_dates(html2, "2026-11-16", "2026-11-16")
    html4, img_changed = stamp_article_image(html3)
    if changed or date_changed or img_changed:
        guide.write_text(html4, encoding="utf-8")
        counts["guides"] += 1

    print(
        "machine schema:",
        counts["tools"],
        "tool pages,",
        counts["tasks"],
        "task pages,",
        counts["guides"],
        "guide pages",
    )


if __name__ == "__main__":
    main()
