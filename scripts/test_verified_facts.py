#!/usr/bin/env python3
"""Verified-facts block: only stored facts, pilot allowlist, dates move only when the wording changes."""
import json
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
import build_verified_facts as vf

BANNED = ("fully automated", "hand-tested", "personally reviewed")


class FactsTests(unittest.TestCase):
    def test_pilot_allowlist_is_twenty_and_keeps_the_required_pages(self):
        mode, slugs = vf.load_config()
        self.assertEqual(mode, "pilot")
        self.assertEqual(len(slugs), 20)
        self.assertEqual(len(set(slugs)), 20)
        self.assertIn("magentic-ui", slugs)
        self.assertIn("exa", slugs)

    def test_link_check_uses_a_stored_result_and_skips_a_missing_date(self):
        tool = {"verified": "2026-12-01", "link_status": ""}
        self.assertEqual(
            vf.link_sentence(tool, None, ""),
            "Link check: the official link was checked on December 1, 2026.",
        )
        dead = {"link_status": "dead", "checked": "2026-12-02"}
        self.assertIn("not reachable", vf.link_sentence(dead, None, ""))
        self.assertIsNone(vf.link_sentence({"verified": ""}, None, ""))
        up = vf.link_sentence({"verified": "2026-12-01"}, {"url": 200}, "2026-12-09 04:20")
        self.assertEqual(up, "Link check: the official link was up on December 9, 2026.")

    def test_handshake_line_only_when_the_server_answered(self):
        self.assertIsNone(vf.handshake_sentence(None))
        self.assertIsNone(vf.handshake_sentence({"outcome": "needs_auth", "tool_count": None, "ts": "2026-11-18T22:37:25Z"}))
        self.assertIsNone(vf.handshake_sentence({"outcome": "failed", "ts": "2026-11-18T22:37:25Z"}))
        line = vf.handshake_sentence({"outcome": "responded", "tool_count": 2, "ts": "2026-11-18T22:37:25Z"})
        self.assertEqual(line, "MCP handshake: the server answered on November 18, 2026 and listed 2 tools.")
        one = vf.handshake_sentence({"outcome": "responded", "tool_count": 1, "ts": "2026-11-18T22:37:25Z"})
        self.assertIn("1 tool", one)
        self.assertNotIn("1 tools", one)

    def test_pricing_skips_unknown_and_long_tables(self):
        self.assertIsNone(vf.pricing_sentence({"pricing": "See site", "pricing_detail": ""}))
        self.assertIsNone(vf.pricing_sentence({"pricing": "", "pricing_detail": ""}))
        self.assertEqual(
            vf.pricing_sentence({"pricing": "Freemium", "pricing_detail": "Paid API with free credits"}),
            "Pricing, as the maker states it: Paid API with free credits.",
        )
        long = "Usage-based " + ("$1 " * 80)
        self.assertEqual(
            vf.pricing_sentence({"pricing": "Paid", "pricing_detail": long}),
            "Pricing, as the maker states it: Paid.",
        )
        self.assertEqual(
            vf.pricing_sentence({"pricing": "Paid", "pricing_detail": "Requires a paid plan."}),
            "Pricing, as the maker states it: Requires a paid plan.",
        )

    def test_rank_and_missing_fields(self):
        tool = {"pricing": "Open source", "pricing_detail": "", "verified": "2026-12-01", "category": "MCP servers"}
        lines, missing = vf.sentences_for(tool, None, "", None, (4, 10, "MCP servers"))
        self.assertEqual(missing, ["handshake"])
        self.assertIn("Category rank: 4 of 10 on the MCP servers page.", lines)
        text = " ".join(lines).lower()
        for banned in BANNED:
            self.assertNotIn(banned, text)

    def test_date_stamp_inside_the_block_does_not_count_as_new_wording(self):
        old = vf.facts_html(["Link check: the official link was up on December 1, 2026."])
        new = vf.facts_html(["Link check: the official link was up on December 9, 2026."])
        self.assertEqual(vf.plan_update(old, new), "dates")
        changed = vf.facts_html(["Link check: the official link did not respond on December 9, 2026."])
        self.assertEqual(vf.plan_update(old, changed), "substance")
        self.assertEqual(vf.plan_update(old, old), "same")
        self.assertEqual(vf.plan_update("", old), "substance")

    def test_block_lands_under_the_updated_line_and_can_be_replaced(self):
        page = '<p class="lede">Hello.</p><p class="updated">Updated <time datetime="2026-10-18">October 18, 2026</time></p><a class="gencall" href="../generate.html">x</a>'
        block = vf.facts_html(["Pricing, as the maker states it: Open source."])
        once = vf.place_block(page, block)
        self.assertLess(once.index("updated"), once.index("vf:facts"))
        self.assertLess(once.index("/vf:facts"), once.index("gencall"))
        twice = vf.place_block(once, block)
        self.assertEqual(once, twice)
        self.assertEqual(twice.count("<!--vf:facts-->"), 1)

    def test_category_order_skips_discontinued_and_keeps_directory_order(self):
        tools = [
            {"slug": "a", "category": "research", "seed": True, "maturity": "Active"},
            {"slug": "b", "category": "research", "seed": True, "maturity": "Discontinued"},
            {"slug": "c", "category": "research", "seed": True, "maturity": "Active"},
        ]
        pos = vf.category_positions(tools)
        self.assertEqual(pos["a"], (1, 2, "research"))
        self.assertEqual(pos["c"], (2, 2, "research"))
        self.assertNotIn("b", pos)

    def test_committed_pilot_pages_keep_titles_and_match_sitemap_dates(self):
        mode, slugs = vf.load_config()
        self.assertEqual(mode, "pilot")
        tools = {row["slug"]: row for row in json.load(open("tools.json", encoding="utf-8"))}
        dates = json.load(open("data/verified_facts_dates.json", encoding="utf-8"))
        lastmod = json.load(open("data/lastmod.json", encoding="utf-8"))["__tools__"]
        sm = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]*)</lastmod>", "".join(open(n, encoding="utf-8").read() for n in sorted(__import__("glob").glob("sitemap-*.xml")) if n not in ("sitemap-core.xml", "sitemap-priority.xml"))))
        core = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]*)</lastmod>", open("sitemap-core.xml", encoding="utf-8").read()))
        self.assertEqual(set(dates), set(slugs))
        for slug in slugs:
            html = open(f"tools/{slug}.html", encoding="utf-8").read()
            self.assertIn("<!--vf:facts-->", html, slug)
            self.assertEqual(html.count("<!--vf:facts-->"), 1, slug)
            self.assertIn("<h2 style=\"font-size:15px;margin:0 0 8px\">Verified facts</h2>", html)
            name = tools[slug]["name"]
            title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
            self.assertIn(name, title)
            self.assertIn("AgentScout", title)
            url = f"https://agentscouthq.com/tools/{slug}.html"
            day = dates[slug]
            self.assertEqual(sm[url], day, slug)
            self.assertEqual(lastmod[slug][1], day, slug)
            if url in core:
                self.assertEqual(core[url], day, slug)
            updated = re.search(r'<p class="updated">Updated <time datetime="([^"]+)"', html)
            modified = re.search(r'"@type": "WebPage"[^{]*?"dateModified": "([^"]+)"', html)
            self.assertEqual(updated.group(1), day, slug)
            self.assertEqual(modified.group(1), day, slug)
            block = re.search(r"<!--vf:facts-->.*?<!--/vf:facts-->", html, re.S).group(0).lower()
            for banned in BANNED:
                self.assertNotIn(banned, block, slug)
            self.assertNotIn("noindex", html[html.find("<!--vf:facts-->"):html.find("<!--/vf:facts-->")])


if __name__ == "__main__":
    unittest.main()
