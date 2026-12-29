#!/usr/bin/env python3
"""Catalog counts on the public site must be exact: no floor, no trailing plus.

Legal or price sentences may still use '+' for something other than a catalog
count (for example "$0–$99" or "4x+ longer"). Maker copy such as "9,000+ apps"
is not an AgentScout catalog total.
"""
from __future__ import annotations

import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNTS = json.loads((ROOT / "data" / "site_counts.json").read_text(encoding="utf-8"))

SKIP_DIRS = {
    ".git", "node_modules", "pagefind", "bot-packages", "preview", "data",
    "tools", "news", "og", "assets", "r",
}
SKIP_FILES = {
    "tools.json", "tool_rich.json", "news-archive.json", "news-history.json",
}

# AgentScout catalog totals with a trailing plus, or a thousands floor plus.
ROUNDED = re.compile(
    r"(?<![\d,])("
    r"\d{1,3}(?:,\d{3})+\+"
    r"|\d{3,}\+"
    r")\s*("
    r"AI agent tools|AI agents|MCP servers|MCPs|sitemap pages|indexed pages|"
    r"tools|pages|categories|templates|followers|listings"
    r")\b",
    re.I,
)
FLOOR_K = re.compile(r"floorK|thousand_floor|hundred_floor|pitch_pages_floor")
DATA_K_PLUS = re.compile(r"data-live-(?:tools|pages)-k[^>]*>\s*[\d,]+\+")
FOLLOWERS_PLUS = re.compile(
    r"(?:data-live-(?:x-followers|clampdown)[^>]*>\s*[\d,]+\+)|(?:[\d,]+\+\s+combined (?:followers|reach))"
)


def iter_public():
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name in SKIP_FILES:
                continue
            if not name.endswith((".html", ".txt", ".js", ".json")):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith(("api/tools", "cloudflare-mcp-worker/", "scripts/")):
                continue
            yield rel, path.read_text(encoding="utf-8", errors="ignore")


class ExactCatalogCountTests(unittest.TestCase):
    def test_helpers_return_exact_labels(self):
        import sys
        sys.path.insert(0, str(ROOT))
        import build_counts
        self.assertEqual(build_counts.pitch_tools_label(6748), "6,748 AI agent tools")
        self.assertEqual(build_counts.pitch_mcp_label(3322), "3,322 MCP servers")
        self.assertEqual(build_counts.headline_tools_label(6748), "6,748 AI agent tools")
        self.assertEqual(build_counts.headline_mcp_label(3322), "3,322 MCP servers")
        self.assertEqual(build_counts.thousand_floor(6748), 6748)
        self.assertEqual(build_counts.hundred_floor(3322), 3322)
        self.assertEqual(build_counts.pitch_pages_floor(7662), 7662)

    def test_live_metrics_script_does_not_floor(self):
        src = (ROOT / "build_sponsor.py").read_text(encoding="utf-8")
        self.assertNotIn("floorK", src)
        self.assertNotIn('fmt(floorK', src)
        self.assertIn('setAll("[data-live-tools-k]",fmt(m.tools_count))', src)
        self.assertIn('setAll("[data-live-pages-k]",fmt(m.indexed_pages_count))', src)
        self.assertIn('setAll("[data-live-x-followers]",fmt(m.x_combined_followers))', src)
        self.assertNotIn('fmt(m.x_combined_followers)+"+"', src)

    def test_built_pages_and_js_have_no_rounded_catalog_counts(self):
        bad = []
        tools = int(COUNTS["tools"])
        mcp = int(COUNTS["mcp_servers"])
        pages = int(COUNTS["pages_sitemap"])
        floors = {
            (tools // 1000) * 1000,
            (mcp // 1000) * 1000,
            (pages // 1000) * 1000,
            (tools // 100) * 100,
            (mcp // 100) * 100,
        }
        for rel, text in iter_public():
            if FLOOR_K.search(text) and rel.endswith((".js", ".html")):
                if "floorK" in text:
                    bad.append(f"{rel}: floorK still present")
            if DATA_K_PLUS.search(text):
                bad.append(f"{rel}: data-live-*-k still shows a rounded plus count")
            if FOLLOWERS_PLUS.search(text):
                bad.append(f"{rel}: follower count still uses +")
            for m in ROUNDED.finditer(text):
                raw = m.group(1)
                n = int(raw[:-1].replace(",", ""))
                label = m.group(2).lower()
                window = text[max(0, m.start() - 80): m.end() + 40].lower()
                # Maker or third-party claims, not AgentScout catalog totals.
                if any(s in window for s in ("as the maker", "zapier", "apps", "roles", "brands", "submissions")):
                    continue
                if n in floors or n in {6000, 7000, 3000, 6700, 3300, 3200}:
                    bad.append(f"{rel}: {m.group(0).strip()}")
                    continue
                # Exact catalog number with a plus is still wrong.
                if n in {tools, mcp, pages, int(COUNTS["categories"]), int(COUNTS["bot_templates"])}:
                    bad.append(f"{rel}: {m.group(0).strip()}")
                    continue
                if "catalog" in window or "directory" in window or "agentscout" in window:
                    if label in {"ai agent tools", "mcp servers", "sitemap pages", "indexed pages", "followers"}:
                        bad.append(f"{rel}: {m.group(0).strip()}")
        self.assertFalse(bad, "\n".join(bad[:60]))

    def test_submit_hero_prints_exact_counts(self):
        html = (ROOT / "submit.html").read_text(encoding="utf-8")
        tools = f"{COUNTS['tools']:,}"
        pages = f"{COUNTS['pages_sitemap']:,}"
        self.assertIn(tools, html)
        self.assertIn(pages, html)
        self.assertNotIn("6,000+", html)
        self.assertNotIn("7,000+", html)
        self.assertRegex(html, rf'data-live-tools[^>]*>{re.escape(tools)}<')
        self.assertRegex(html, rf'data-live-pages[^>]*>{re.escape(pages)}<')


if __name__ == "__main__":
    unittest.main()
