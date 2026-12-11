#!/usr/bin/env python3
"""Indexability guard for the Oct 20-24 Web click pages.

Those four tool URLs stay indexable. The Nov 4 thin-page rule is gone, so a
short unenriched tool page is indexable too. Kagi Search (id 5699) is the
tool-page exception and is not one of these four.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENRICHED = ("cloudcli", "antinode-clear", "luma-dream-machine", "scout-outcrawl")
FIELDS = ("long", "who", "features")


def _words(text):
    return len(re.findall(r"[A-Za-z0-9']+", text))


class ClickRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = {x["slug"]: x for x in json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))}
        cls.rich = json.loads((ROOT / "tool_rich.json").read_text(encoding="utf-8"))
        cls.sitemap = "".join(p.read_text(encoding="utf-8") for p in sorted(ROOT.glob("sitemap*.xml")))  # Dec 10 split: index + section files
        cls.rule = (ROOT / "build_site.py").read_text(encoding="utf-8")
        cls.links = (ROOT / "build_intlinks.py").read_text(encoding="utf-8")

    def test_thin_page_rule_is_not_in_the_build(self):
        self.assertNotIn("NEW_TOOL_CAP", self.rule)
        self.assertNotIn("THIN_WORDS", self.rule)
        self.assertNotIn("def apply_thin_page_rule", self.rule)

    def test_enriched_click_pages_are_eligible_and_in_the_sitemap(self):
        for slug in ENRICHED:
            record = self.rich[slug]
            self.assertEqual(record.get("kind"), "lite", slug)
            for field in FIELDS:
                self.assertTrue(record.get(field), slug + " " + field)
            prose = " ".join(record["long"]) + " " + record["who"] + " " + " ".join(record["features"])
            self.assertGreaterEqual(_words(prose), 80, slug)
            page = (ROOT / "tools" / f"{slug}.html").read_text(encoding="utf-8")
            self.assertNotIn('name="robots" content="noindex', page[:2500], slug)
            self.assertIn(f">What is {self.tools[slug]['name']}?</h2>", page, slug)
            self.assertIn(f"https://agentscouthq.com/tools/{slug}.html", self.sitemap)

    def test_enrichment_does_not_copy_an_unverified_benchmark(self):
        scout = json.dumps(self.rich["scout-outcrawl"])
        self.assertNotIn("92.5", scout)
        self.assertNotIn("81.4", scout)
        page = (ROOT / "tools" / "scout-outcrawl.html").read_text(encoding="utf-8")
        self.assertNotIn("92.5", page)

    def test_a_short_unenriched_page_is_indexable(self):
        found = None
        for tool in self.tools.values():
            if tool.get("id") == 5699 or tool["slug"] == "kagi-search":
                continue
            if tool["slug"] in self.rich:
                continue
            if _words(tool.get("description") or "") >= 80:
                continue
            path = ROOT / "tools" / f"{tool['slug']}.html"
            if not path.exists():
                continue
            head = path.read_text(encoding="utf-8")[:2500]
            self.assertNotIn('name="robots" content="noindex', head, tool["slug"])
            loc = f"https://agentscouthq.com/tools/{tool['slug']}.html"
            self.assertIn(loc, self.sitemap, tool["slug"])
            found = tool["slug"]
            break
        self.assertIsNotNone(found)

    def test_agent_infra_is_linked_and_the_old_best_url_is_not(self):
        self.assertIn('("categories/agent-infra.html"', self.links)
        self.assertNotIn("best/mcp-servers.html", self.links)
        n = sum(1 for tool in self.tools.values() if tool["category"] == "agent infra")
        # Nov 9 2026: homepage Popular lists pills removed; hub pages still carry the chip block.
        hub = (ROOT / "categories" / "index.html").read_text(encoding="utf-8")
        self.assertIn(f'href="../categories/agent-infra.html">All {n:,} agent infra tools</a>', hub)
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("<!--il:pop-->", home)
        self.assertIn("<!--il:footpop-->", home)
        self.assertIn(
            'name="robots" content="noindex,follow"',
            (ROOT / "best" / "mcp-servers.html").read_text(encoding="utf-8")[:2000],
        )


if __name__ == "__main__":
    unittest.main()
