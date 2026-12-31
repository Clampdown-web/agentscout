#!/usr/bin/env python3
"""Featured placements: $15 Fast-Track stays off homepage Featured, Latest tools
and category pages render a multi-card pin box, and empty pages render no box."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import atexit
import build_extras  # noqa: E402

atexit.unregister(build_extras._apply_featured)

import build_featured  # noqa: E402
import build_sponsor  # noqa: E402


def _tool(slug, name, category="MCP servers"):
    return {
        "slug": slug,
        "name": name,
        "category": category,
        "description": f"{name} helps agents complete a real workflow with a checked listing.",
        "pricing": "Freemium",
        "logo": f"assets/logos/{slug}.png",
        "website": f"https://{slug}.example",
        "url": f"https://{slug}.example",
    }


NEW_HTML = """<!doctype html><html><body>
<nav class="sitenav">Header</nav>
<main>
<div class="crumb"><a href="./">AgentScout</a> / New tools</div>
<section class="calm">
<h1 style="text-align:left">Latest tools</h1>
<p class="lede">Intro paragraph for the Latest tools page.</p>
<h2 class="rgroup" id="makers">Submitted by makers</h2>
<div class="grid rgrid" id="makers-grid"></div>
</section>
</main>
</body></html>
"""

CAT_HTML = """<!doctype html><html><body>
<nav class="sitenav">Header</nav>
<main>
<h1>MCP servers</h1>
<div class="grid" data-pg id="cgrid"></div>
</main>
</body></html>
"""

INDEX_HTML = """<!doctype html><html><body>
<nav class="sitenav">Header</nav>
<main id="main"><header class="hero"><h1>Home</h1></header>
<section id="services">Services</section>
</main>
</body></html>
"""


class FeaturedPlacementTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(lambda: os.chdir(self.cwd))
        os.makedirs("categories")
        os.makedirs("data")
        tools = [
            _tool("alpha-mcp", "Alpha MCP"),
            _tool("beta-mcp", "Beta MCP"),
            _tool("gamma-mcp", "Gamma MCP"),
            _tool("delta-pin", "Delta Pin"),
            _tool("echo-sponsor", "Echo Sponsor"),
        ]
        json.dump(tools, open("tools.json", "w"))
        open("new.html", "w").write(NEW_HTML)
        open("categories/mcp-servers.html", "w").write(CAT_HTML)
        open("index.html", "w").write(INDEX_HTML)
        open("build_site.py", "w").write("SPONSOR_ENABLED = False\n")
        json.dump({"name": "", "pitch": "", "url": ""}, open("data/sponsor_bar.json", "w"))
        self.featured_path = os.path.join(self.tmp.name, "featured-fixture.json")
        os.environ["FEATURED_JSON"] = self.featured_path
        self.addCleanup(lambda: os.environ.pop("FEATURED_JSON", None))

    def _write_featured(self, rows):
        json.dump(rows, open(self.featured_path, "w"))

    def test_fast_track_default_scope_is_new_plus_category(self):
        tool = _tool("alpha-mcp", "Alpha MCP")
        self.assertEqual(
            build_featured._default_scope(tool, {"paid": True}),
            ["new", "mcp-servers"],
        )
        self.assertEqual(
            build_featured._default_scope(tool, {"paid": True, "amount": 49}),
            ["homepage", "new", "mcp-servers"],
        )
        self.assertEqual(
            build_featured._default_scope(tool, {"paid": True, "amount": 99}),
            ["homepage", "new", "mcp-servers"],
        )

    def test_homepage_featured_is_reserved_for_49_and_99(self):
        self.assertFalse(build_featured._home_ok({"paid": True}))
        self.assertFalse(build_featured._home_ok({"paid": True, "amount": 15}))
        self.assertTrue(build_featured._home_ok({"paid": True, "amount": 49}))
        self.assertTrue(build_featured._home_ok({"paid": True, "amount": 99}))
        self.assertFalse(build_featured._home_ok({"paid": True, "amount": 39}))
        self.assertFalse(build_featured._home_ok({"paid": True, "amount": 59}))
        tool = _tool("alpha-mcp", "Alpha MCP")
        self.assertEqual(
            build_featured._default_scope(tool, {"paid": True, "amount": 39}),
            ["new", "mcp-servers"],
        )
        self.assertEqual(
            build_featured._default_scope(tool, {"paid": True, "amount": 59}),
            ["new", "mcp-servers"],
        )

    def test_three_fast_tracks_render_on_new_and_category_not_homepage(self):
        self._write_featured([
            {"slug": "alpha-mcp", "paid": True, "amount": 15, "since": "2026-12-28",
             "expires": "2099-01-01", "scope": ["new", "mcp-servers"]},
            {"slug": "beta-mcp", "paid": True, "amount": 15, "since": "2026-12-27",
             "expires": "2099-01-01", "scope": ["new", "mcp-servers"]},
            {"slug": "gamma-mcp", "paid": True, "amount": 15, "since": "2026-12-26",
             "expires": "2099-01-01", "scope": ["new", "mcp-servers"]},
        ])
        build_featured.run()
        new = open("new.html").read()
        cat = open("categories/mcp-servers.html").read()
        home = open("index.html").read()
        self.assertIn('id="featlist"', new)
        self.assertIn("feat-pin", new)
        self.assertLess(new.find('class="lede"'), new.find('id="featlist"'))
        self.assertLess(new.find('id="featlist"'), new.find('id="makers"'))
        self.assertEqual(new.count('class="fmini fbig'), 3)
        self.assertIn("grid-template-columns:repeat(3,minmax(0,1fr))", new)
        self.assertIn("scroll-snap-type:x mandatory", new)
        self.assertIn("contain:paint", new)
        self.assertIn('id="featlist"', cat)
        self.assertEqual(cat.count('class="fmini fbig'), 3)
        self.assertIn("grid-template-columns:repeat(3,minmax(0,1fr))", cat)
        self.assertNotIn('id="featlist"', home)
        self.assertNotIn("Alpha MCP", home)

    def test_49_and_99_default_scope_covers_homepage_new_and_category(self):
        self._write_featured([
            {"slug": "delta-pin", "paid": True, "amount": 49, "since": "2026-12-28",
             "expires": "2099-01-01"},
            {"slug": "echo-sponsor", "paid": True, "amount": 99, "since": "2026-12-27",
             "expires": "2099-01-01"},
        ])
        build_featured.run()
        home = open("index.html").read()
        new = open("new.html").read()
        cat = open("categories/mcp-servers.html").read()
        self.assertIn('id="featlist"', home)
        self.assertIn("Delta Pin", home)
        self.assertIn("Echo Sponsor", home)
        self.assertIn('id="featlist"', new)
        self.assertIn("Delta Pin", new)
        self.assertIn("Echo Sponsor", new)
        self.assertIn('id="featlist"', cat)
        self.assertIn("Delta Pin", cat)
        self.assertIn("Echo Sponsor", cat)
        self.assertTrue(build_featured._new_ok({"paid": True, "amount": 49}, {"homepage", "mcp-servers"}))
        self.assertTrue(build_featured._new_ok({"paid": True, "amount": 99}, {"homepage", "mcp-servers"}))
        self.assertFalse(build_featured._home_ok({"paid": True, "amount": 15}))

    def test_zero_active_entries_render_no_empty_box(self):
        self._write_featured([
            {"slug": "alpha-mcp", "paid": True, "amount": 15, "expires": "2020-01-01",
             "scope": ["new", "mcp-servers"]},
        ])
        build_featured.run()
        self.assertNotIn('id="featlist"', open("new.html").read())
        self.assertNotIn('id="featlist"', open("categories/mcp-servers.html").read())
        self.assertNotIn('id="featlist"', open("index.html").read())

    def test_historical_featured_json_on_main_is_untouched_shape(self):
        live = json.loads((ROOT / "featured.json").read_text())
        self.assertEqual([row["slug"] for row in live], ["kurodyne", "staticbox", "testmu-embody", "altus-cafe"])
        for row in live:
            self.assertTrue(row.get("scope"))


class SponsorBarPlacementTest(unittest.TestCase):
    def test_bar_is_slim_in_flow_under_header(self):
        html = build_sponsor.bar_html({
            "name": "Example Sponsor",
            "pitch": "Ships a useful agent",
            "url": "https://example.com",
        })
        self.assertIn('id="sponsorbar"', html)
        self.assertNotIn("position:fixed", html)
        self.assertNotIn("bottom:12px", html)
        self.assertIn("border-bottom:1px solid var(--line)", html)

    def test_nested_bar_logo_uses_page_depth(self):
        html = build_sponsor.bar_html({
            "name": "Example Sponsor",
            "pitch": "Ships a useful agent",
            "url": "https://example.com",
            "logo": "assets/logos/pixeltable.png",
        }, "../")
        self.assertIn('src="../assets/logos/pixeltable.png"', html)
        for page in ("videos/index.html", "bot-store/index.html"):
            text = (ROOT / page).read_text(encoding="utf-8")
            self.assertNotIn('src="assets/logos/pixeltable.png"', text)
            if "pixeltable.png" in text:
                self.assertIn('src="../assets/logos/pixeltable.png"', text)

    def test_apply_bar_inserts_after_nav(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cwd = os.getcwd()
        os.chdir(tmp.name)
        self.addCleanup(lambda: os.chdir(cwd))
        os.makedirs("data")
        json.dump({
            "name": "Example Sponsor",
            "pitch": "Ships a useful agent",
            "url": "https://example.com",
        }, open("data/sponsor_bar.json", "w"))
        open("index.html", "w").write(INDEX_HTML)
        n = build_sponsor.apply_bar(True)
        self.assertEqual(n, 1)
        page = open("index.html").read()
        self.assertLess(page.find("</nav>"), page.find('id="sponsorbar"'))
        self.assertLess(page.find('id="sponsorbar"'), page.find('class="hero"'))
        self.assertNotIn("position:fixed", page[page.find("SPONSORBAR-START"):page.find("SPONSORBAR-END")])


class LatestToolsHeadingTest(unittest.TestCase):
    def test_generator_and_built_page_use_latest_tools_heading(self):
        recent = (ROOT / "build_recent.py").read_text(encoding="utf-8")
        page = (ROOT / "new.html").read_text(encoding="utf-8")
        self.assertIn('>Latest tools</h1>', recent)
        self.assertNotIn('>New AI agent tools</h1>', recent)
        self.assertIn('Latest <span class="hl">tools</span>', page)
        self.assertNotIn('>New AI agent tools</h1>', page)
        self.assertIn('rel="canonical" href="https://agentscouthq.com/new.html"', page)


class SubmitCopyTest(unittest.TestCase):
    def test_fast_track_copy_matches_latest_tools_and_current_visuals(self):
        page = (ROOT / "submit.html").read_text(encoding="utf-8")
        gen = (ROOT / "build_sponsor.py").read_text(encoding="utf-8")
        for text in (page, gen):
            self.assertIn("Latest tools", text)
            self.assertIn("category Featured pin", text)
            self.assertNotIn("custom visual card", text)
            self.assertIn("branded launch visual or product artwork", text)
        self.assertIn("https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e", page)
        self.assertIn("https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00", page)
        self.assertIn("https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01", page)
        self.assertIn("https://buy.stripe.com/5kQ4gAa5d5hlcxf9zBe7m0E", page)
        self.assertIn("https://buy.stripe.com/bJe9AUgtBh03gNvdPRe7m0F", page)
        self.assertIn('id="tier-sidespot"', page)
        self.assertIn('data-pkg-card="free"', page)
        self.assertIn('data-pkg-card="fast_29"', page)
        self.assertIn('data-pkg-card="rail_39"', page)
        self.assertIn('data-pkg-card="featured_49"', page)
        self.assertIn('data-pkg-card="sponsor_99"', page)
        self.assertIn("submit-stats", page)
        self.assertIn("$39/month Sponsor Rail + Fast-Track", page)
        self.assertIn(
            "(first-come, first-served — if booked, you still get everything else plus the next available top-10 Coming in Hot spot, like #2 or #3)",
            page,
        )


if __name__ == "__main__":
    unittest.main()
