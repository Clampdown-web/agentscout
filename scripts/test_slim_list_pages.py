#!/usr/bin/env python3
"""Heavy non-category list pages stay small, with a capped ItemList and on-demand listings."""
from __future__ import annotations

import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 300_000
ITEMLIST_CAP = 100
PAGES = {
    "tasks/connecting-tools-mcp.html": {
        "h1": "How to connect AI agents to your tools with MCP, by use case",
        "title": "Connect AI agents to your tools with MCP · AgentScout",
        "api": "../api/tools.json",
    },
    "free-tools.html": {
        "h1": "Free AI agent tools",
        "title": "Free AI Agent Tools: Open-Source &amp; Free Tiers · AgentScout",
        "api": "api/tools.json",
    },
    "tasks/writing-code.html": {
        "h1": "Best AI agents for writing code (2026)",
        "title": "Best AI agents for writing code (2026) · AgentScout",
        "api": "../api/tools.json",
    },
}


def _html(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _visible(html: str) -> str:
    return re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S | re.I)


def _itemlist(html: str) -> dict:
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        data = json.loads(raw)
        nodes = data.get("@graph") if isinstance(data, dict) else None
        if not isinstance(nodes, list):
            continue
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "ItemList":
                return node
    raise AssertionError("no ItemList JSON-LD")


class SlimListPageTest(unittest.TestCase):
    def test_target_pages_are_under_300kb_with_capped_itemlist(self):
        for rel, expect in PAGES.items():
            path = ROOT / rel
            html = path.read_text(encoding="utf-8")
            size = path.stat().st_size
            self.assertLess(size, MAX_BYTES, f"{rel} is {size} bytes")
            self.assertIn(f"<title>{expect['title']}</title>", html, rel)
            self.assertRegex(html, rf"<h1\b[^>]*>{re.escape(expect['h1'])}</h1>")
            self.assertNotIn('content="noindex', html[:2500], rel)
            self.assertNotIn('id="fx-rest"', html, rel)
            node = _itemlist(html)
            items = node.get("itemListElement") or []
            self.assertLessEqual(len(items), ITEMLIST_CAP, rel)
            self.assertGreater(int(node.get("numberOfItems") or 0), ITEMLIST_CAP, rel)
            self.assertGreater(int(node["numberOfItems"]), len(items), rel)
            imgs = _visible(html).count("<img")
            self.assertGreaterEqual(imgs, 50, f"{rel} img count {imgs}")
            self.assertLessEqual(imgs, 90, f"{rel} img count {imgs}")
            self.assertIn('id="slim-more"', html, rel)
            self.assertIn(expect["api"], html, rel)
            self.assertIn('id="slim-list"', html, rel)

    def test_task_pages_keep_section_headings_and_full_counts(self):
        mcp = _html("tasks/connecting-tools-mcp.html")
        self.assertIn('class="badges stchips"', mcp)
        self.assertIn('id="st-mcp-servers"', mcp)
        self.assertIn("(981)", mcp)
        self.assertIn('id="repos"', mcp)
        self.assertIn("Related tasks", mcp)
        node = _itemlist(mcp)
        self.assertEqual(node["numberOfItems"], 3701)
        self.assertEqual(len(node["itemListElement"]), 100)
        cards = len(re.findall(r'<a class="card tile"', _visible(mcp)))
        self.assertEqual(cards, 50)

        code = _html("tasks/writing-code.html")
        self.assertIn('class="badges stchips"', code)
        self.assertIn("See the full list →", code)
        node = _itemlist(code)
        self.assertEqual(node["numberOfItems"], 1177)
        self.assertEqual(len(node["itemListElement"]), 100)
        self.assertEqual(len(re.findall(r'<a class="card tile"', _visible(code))), 50)

    def test_free_tools_keeps_featured_calculators_and_category_links(self):
        html = _html("free-tools.html")
        self.assertIn("Featured: free from AgentScout", html)
        self.assertIn('id="agentscout-tools"', html)
        self.assertIn("All MCP servers tools →", html)
        self.assertIn('id="mcp-servers"', html)
        counts = json.loads((ROOT / "data" / "site_counts.json").read_text(encoding="utf-8"))
        self.assertIn(f"{counts['free_tools']} free and open-source AI agent tools in {counts['free_categories']} categories", html)
        node = _itemlist(html)
        self.assertEqual(node["numberOfItems"], counts["free_tools"] + 2)
        self.assertEqual(len(node["itemListElement"]), 100)
        rows = len(re.findall(r'<li style="margin:0 0 10px"><a href="tools/', _visible(html)))
        self.assertEqual(rows, 50)
        self.assertIn("quality-guide", html)
        self.assertIn("xl:fthubbest", html)
        self.assertIn("xl:ftroles", html)

    def test_subtask_itemlists_over_100_are_capped_and_truthful(self):
        capped = 0
        for path in sorted((ROOT / "tasks").glob("*.html")):
            if path.name == "index.html":
                continue
            html = path.read_text(encoding="utf-8")
            try:
                node = _itemlist(html)
            except Exception:
                continue
            items = node.get("itemListElement") or []
            n = node.get("numberOfItems")
            if path.stem in ("connecting-tools-mcp", "writing-code"):
                continue
            is_subtask = bool(re.search(r'<div class="crumb">.*?Tasks</a> / <a href="[^"]+\.html">.*?</a> / ', html))
            if isinstance(n, int) and n > ITEMLIST_CAP and is_subtask:
                self.assertLessEqual(len(items), ITEMLIST_CAP, path.name)
                self.assertGreater(n, len(items), path.name)
                capped += 1
            elif isinstance(n, int) and n <= ITEMLIST_CAP:
                self.assertEqual(len(items), n, path.name)
        self.assertGreaterEqual(capped, 1)


if __name__ == "__main__":
    os.chdir(ROOT)
    unittest.main()
