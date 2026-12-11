#!/usr/bin/env python3
"""The browser how-to stays indexable, linked, and tied to real listings."""
from __future__ import annotations

import json
import re
import unittest
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "guides" / "how-to-choose-a-browser-for-ai-agents.html"
HUB = ROOT / "guides" / "index.html"
CANON = "https://agentscouthq.com/guides/how-to-choose-a-browser-for-ai-agents.html"
TITLE = "How to Choose a Browser for AI Agents · AgentScout"
DESC = (
    "A plain guide to a browser for AI agents: when you need one, local versus cloud, "
    "browser MCP servers, what they cost, and how to keep logins safe."
)
ALLOWED_TOOLS = {
    "browser-use", "browserbase", "steel", "skyvern", "stagehand",
    "playwright-mcp", "browseros", "chrome-devtools-mcp", "playwriter",
    "lightpanda", "magentic-ui", "anchor-action-index",
}
LINKED = [
    "tasks/browsing-the-web.html",
    "best/ai-browser-agents.html",
    "best/open-source-browser-automation-agents.html",
    "s/open-source-browser-agents.html",
    "mcp/browser-automation-mcp-servers.html",
    "guides/how-to-crawl-websites-for-ai-agents.html",
]
LIST_HREFS = [
    "../tasks/browsing-the-web.html",
    "../best/ai-browser-agents.html",
    "../best/open-source-browser-automation-agents.html",
    "../s/open-source-browser-agents.html",
    "../categories/browser-computer-use.html",
    "../mcp/browser-automation-mcp-servers.html",
    "../guides/how-to-crawl-websites-for-ai-agents.html",
    "../tasks/web-scraping.html",
    "../submit.html",
    "../newsletter.html",
]


def _visible(html: str) -> str:
    main = re.search(r"<main\b[^>]*>(.*)</main>", html, re.S)
    body = main.group(1) if main else html
    body = re.sub(r"(?is)<script\b[^>]*>.*?</script\b[^>]*>", " ", body)
    body = re.sub(r"<[^>]+>", " ", body)
    return unescape(re.sub(r"\s+", " ", body))


class BrowserGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = GUIDE.read_text(encoding="utf-8")
        cls.plain = _visible(cls.page)
        cls.hub = HUB.read_text(encoding="utf-8")
        cls.sitemap = "".join(p.read_text(encoding="utf-8") for p in sorted(ROOT.glob("sitemap*.xml")))  # Dec 10 split: index + section files
        cls.llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        cls.noindex = {
            item["url"]
            for item in json.loads((ROOT / "data" / "noindex_list.json").read_text())["pages"]
        }

    def test_query_metadata_and_indexability(self):
        title = re.search(r"<title>(.*?)</title>", self.page, re.S).group(1)
        desc = re.search(r'<meta name="description" content="([^"]*)"', self.page).group(1)
        h1 = unescape(re.search(r"<h1[^>]*>(.*?)</h1>", self.page, re.S).group(1))
        self.assertEqual(title, TITLE)
        self.assertEqual(desc, DESC)
        self.assertIn("browser", h1.lower())
        self.assertIn("ai agents", h1.lower())
        self.assertIn("browser", desc.lower())
        self.assertIn("ai agents", desc.lower())
        self.assertIn("mcp", desc.lower())
        self.assertLessEqual(len(title), 65)
        self.assertLessEqual(len(desc), 156)
        self.assertIn("browser for ai agents", self.plain.lower())
        self.assertIn(f'<link rel="canonical" href="{CANON}">', self.page)
        self.assertIn('name="robots" content="index, follow"', self.page)
        self.assertNotIn("noindex", self.page.lower())
        self.assertIn('property="og:title"', self.page)
        self.assertIn('property="og:description"', self.page)
        self.assertIn('property="og:url"', self.page)
        self.assertIn('property="og:image"', self.page)
        self.assertIn(f"<loc>{CANON}</loc><lastmod>2026-12-03</lastmod>", self.sitemap)
        self.assertIn(CANON, self.llms)
        self.assertIn('href="how-to-choose-a-browser-for-ai-agents.html"', self.hub)
        words = re.findall(r"[A-Za-z0-9$£][A-Za-z0-9$£.'’-]*", self.plain)
        self.assertGreaterEqual(len(words), 1200)

    def test_answer_is_first_and_short(self):
        answer = "A browser for AI agents is a real browser the agent can open"
        self.assertIn(answer, self.plain)
        self.assertLess(self.plain.index(answer), self.plain.index("Do you need a browser at all"))
        lede = re.search(r'class="lede"[^>]*>(.*?)</p>', self.page, re.S).group(1)
        n = len(unescape(re.sub(r"<[^>]+>", " ", lede)).split())
        self.assertGreaterEqual(n, 40)
        self.assertLessEqual(n, 60)

    def test_jsonld_matches_the_visible_faq_and_steps(self):
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', self.page)
        graph = json.loads(blocks[-1])["@graph"]
        types = {node["@type"] for node in graph}
        self.assertEqual(types, {"HowTo", "FAQPage", "Article", "BreadcrumbList"})
        howto = next(node for node in graph if node["@type"] == "HowTo")
        article = next(node for node in graph if node["@type"] == "Article")
        self.assertEqual(article["dateModified"], "2026-12-03")
        self.assertEqual(howto["dateModified"], "2026-12-03")
        self.assertGreaterEqual(len(howto["step"]), 8)
        for step in howto["step"]:
            self.assertIn(step["name"], self.plain)
            self.assertIn(step["text"], self.plain)
        faq = next(node for node in graph if node["@type"] == "FAQPage")
        self.assertGreaterEqual(len(faq["mainEntity"]), 4)
        self.assertLessEqual(len(faq["mainEntity"]), 5)
        for q in faq["mainEntity"]:
            self.assertIn(q["name"], self.plain)
            self.assertIn(q["acceptedAnswer"]["text"], self.plain)
        self.assertIn("Browser", self.page)
        self.assertIn("Crawler", self.page)
        self.assertIn(">API<", self.page)

    def test_tool_and_list_links_are_indexable(self):
        hrefs = set(re.findall(r'href="\.\./tools/([a-z0-9-]+)\.html"', self.page))
        self.assertTrue(hrefs)
        self.assertTrue(hrefs <= ALLOWED_TOOLS, f"unenriched tool links: {hrefs - ALLOWED_TOOLS}")
        anchors = re.findall(r'<a\b[^>]*href="\.\./tools/[a-z0-9-]+\.html"[^>]*>.*?</a>', self.page)
        self.assertGreaterEqual(len(anchors), 8)
        for anchor in anchors:
            slug = re.search(r'href="\.\./tools/([a-z0-9-]+)\.html"', anchor).group(1)
            self.assertIn(f'src="../assets/logos/{slug}.png"', anchor, slug)
            self.assertTrue((ROOT / "assets" / "logos" / f"{slug}.png").is_file(), slug)
        for slug in hrefs:
            url = f"https://agentscouthq.com/tools/{slug}.html"
            page = (ROOT / "tools" / f"{slug}.html").read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn(url, self.noindex, slug)
            self.assertNotIn("noindex", page.lower(), slug)
            self.assertIn(url, self.sitemap, slug)
            self.assertIn("FAQPage", page, slug)
            tools = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
            row = next(x for x in tools if x["slug"] == slug)
            self.assertFalse(row.get("catalog_only"), slug)
        for href in LIST_HREFS:
            self.assertIn(href, self.page, href)
            rel = href[3:]
            url = "https://agentscouthq.com/" + rel
            text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn(url, self.noindex, rel)
            self.assertNotIn('content="noindex', text, rel)
            self.assertIn(url, self.sitemap, rel)

    def test_prices_are_listing_figures_and_prose_stays_plain(self):
        self.assertIn("$0.02", self.plain)
        self.assertIn("$20", self.plain)
        self.assertIn("$0.12", self.plain)
        self.assertIn("$250", self.plain)
        self.assertIn("$29", self.plain)
        self.assertIn("$149", self.plain)
        self.assertNotIn("http://", self.plain.lower())
        self.assertNotIn("https://", self.plain.lower())
        self.assertNotRegex(self.plain, r"\b(?:GET|POST|PUT|PATCH|DELETE)\b")
        self.assertNotRegex(self.plain, r"\bv\d+\.\d+")

    def test_generators_and_contextual_links(self):
        source = (ROOT / "build_guides.py").read_text(encoding="utf-8")
        self.assertIn("BR_GUIDE", source)
        self.assertIn("build_guides.pages()", (ROOT / "build_extras.py").read_text(encoding="utf-8"))
        rel_path = CANON.split("agentscouthq.com/")[1]
        for rel in ("build_best.py", "build_tasks.py", "build_landing.py", "build_mcp_tasks.py"):
            self.assertIn(rel_path, (ROOT / rel).read_text(encoding="utf-8"), rel)
        for rel in LINKED:
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("guides/how-to-choose-a-browser-for-ai-agents.html", text, rel)
        self.assertIn('content="index, follow"', self.hub)


if __name__ == "__main__":
    unittest.main()
