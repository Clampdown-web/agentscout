#!/usr/bin/env python3
"""AI visibility check: regular prices on the page, private sample."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "report-kit"))

import catalog  # noqa: E402

PRICES = json.loads((ROOT / "data" / "ai_visibility_check.json").read_text(encoding="utf-8"))
SAMPLE = PRICES["sample_slug"]
FULL = "https://buy.stripe.com/bJe7sMfpxaBFap7eTVe7m0C"
BUNDLE = "https://buy.stripe.com/28E9AUfpx39dbtb8vxe7m0D"
PROMO = "https://buy.stripe.com/14A4gAdhpeRV2WFaDFe7m0i"
PROMO_BUNDLE = "https://buy.stripe.com/bJe8wQ2CL39d0Ox8vxe7m0k"


class VisibilityPriceTest(unittest.TestCase):
    def test_sell_flag_and_sample_slug(self):
        self.assertEqual(PRICES["sell"], "full")
        self.assertGreaterEqual(len(SAMPLE), 24)
        self.assertNotIn("token", SAMPLE.lower())
        ids = [row["id"] for row in PRICES["products"]]
        self.assertEqual(ids, ["ai-visibility", "mcp-server-test", "bundle"])
        vis = next(row for row in PRICES["products"] if row["id"] == "ai-visibility")
        self.assertEqual(vis["checkout_url"], FULL)
        self.assertEqual(vis["price"], 29)
        self.assertNotIn("intro", vis)
        self.assertTrue(vis["on_page"])
        self.assertTrue(vis["in_catalog"])

    def test_page_shows_regular_buttons_only(self):
        page = (ROOT / "ai-visibility-check.html").read_text(encoding="utf-8")
        shown = [row for row in PRICES["products"] if row.get("on_page")]
        hidden = [row for row in PRICES["products"] if not row.get("on_page")]
        self.assertEqual([row["id"] for row in shown], ["ai-visibility", "bundle"])
        for row in shown:
            price, url = catalog.selling(row, PRICES)
            self.assertIn(url, page)
            self.assertIn(f">${price}<", page)
        for row in hidden:
            self.assertNotIn(row["checkout_url"], page)
        self.assertIn(FULL, page)
        self.assertIn(BUNDLE, page)
        self.assertNotIn(PROMO, page)
        self.assertNotIn(PROMO_BUNDLE, page)
        self.assertNotIn("$79", page)
        self.assertNotIn("$119", page)
        self.assertNotIn("Intro price", page)
        self.assertNotIn("December 31", page)
        self.assertNotIn('<s class="was">', page)
        self.assertEqual(page.count('class="paynote"'), len(shown))
        self.assertIn('href="refunds.html"', page)
        self.assertIn("Questions? Email support@agentscouthq.com", page)
        self.assertIn('href="mcp-test-report.html"', page)
        self.assertIn("G-TGDXK5F13D", page)
        self.assertIn("default-src 'self'", page)
        # Newsletter plus the free teaser form. Paid reports stay Stripe links.
        without_newsletter = re.sub(r'<form class="nlform\b.*?</form>', "", page, flags=re.S | re.I)
        without_forms = re.sub(r'<form id="sf" class="teaser-form".*?</form>', "", without_newsletter, flags=re.S | re.I)
        self.assertNotIn("<form", without_forms.lower())
        self.assertIn('id="free-teaser"', page)
        self.assertIn('id="teaser-email"', page)
        self.assertIn('id="teaser-report"', page)
        self.assertIn('id="teaser-target"', page)
        self.assertIn('id="sf-turnstile"', page)
        self.assertIn("submit-turnstile.js", page)
        self.assertIn("report-teaser.js", page)
        self.assertIn("basic score and one finding", page)
        self.assertIn("This is not an instant result", page)
        self.assertNotIn("noindex", page[:2500])
        self.assertIn("styles.css?v=", page)
        self.assertIn("ai-visibility-check.css?v=", page)
        self.assertIn("web search and AI-style search", page)
        self.assertNotIn("ChatGPT", page)
        self.assertNotIn("Perplexity", page)
        self.assertIn("Delivered within 2 business days", page)

    def test_private_sample_is_noindex_and_absent_from_the_sitemap(self):
        report = ROOT / "r" / SAMPLE / "index.html"
        pdf = ROOT / "r" / SAMPLE / "report.pdf"
        self.assertTrue(report.is_file())
        self.assertGreater(pdf.stat().st_size, 1000)
        html = report.read_text(encoding="utf-8")
        self.assertIn('content="noindex, nofollow"', html)
        self.assertIn('http-equiv="Content-Security-Policy"', html)
        self.assertIn("default-src 'self'", html)
        self.assertIn("#0A0A0B", (ROOT / "assets" / "ai-visibility-report" / "report.css").read_text(encoding="utf-8"))
        self.assertIn("#FF8A3D", html)
        self.assertGreaterEqual(len(re.findall(r'class="sheet\b', html)), 9)
        self.assertNotIn("Chat and Perplexity were not run", html)
        pages = list((ROOT / "assets" / "ai-visibility-report" / "previews").glob("page-*.png"))
        self.assertEqual(len(pages), len(re.findall(r'class="sheet\b', html)))
        self.assertIn("G-TGDXK5F13D", html)
        sitemap = "".join(p.read_text(encoding="utf-8") for p in sorted(ROOT.glob("sitemap*.xml")))  # Dec 10 split: index + section files
        self.assertNotIn(f"/r/{SAMPLE}", sitemap)
        self.assertNotIn("/r/", sitemap)
        self.assertIn("https://agentscouthq.com/ai-visibility-check.html", sitemap)
        kit = (ROOT / "tools" / "report-kit" / "ai-visibility" / "sample.html").read_text(encoding="utf-8")
        self.assertIn('content="noindex, nofollow"', kit)

    def test_catalog_lists_the_check_at_the_regular_price(self):
        products = json.loads((ROOT / "api" / "products.json").read_text(encoding="utf-8"))
        row = next(item for item in products["reports"] if item["id"] == "ai-visibility")
        self.assertEqual(row["price_usd"], 29)
        self.assertEqual(row["checkout_url"], FULL)
        self.assertEqual(row["checkout_url_regular"], FULL)
        self.assertEqual(row["page_url"], "https://agentscouthq.com/ai-visibility-check.html")
        acp = json.loads((ROOT / ".well-known" / "acp.json").read_text(encoding="utf-8"))
        self.assertEqual(products, acp)

    def test_nav_links_the_check_beside_the_mcp_test(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="mcp-test-report.html">MCP server test</a><a href="ai-visibility-check.html">AI visibility check</a>', home)
        tool = (ROOT / "tools" / "agent.html").read_text(encoding="utf-8")
        self.assertIn('href="../mcp-test-report.html">MCP server test</a><a href="../ai-visibility-check.html">AI visibility check</a>', tool)
        refunds = (ROOT / "refunds.html").read_text(encoding="utf-8")
        self.assertIn("MCP server test reports and AI visibility checks", re.sub(r"<[^>]+>", "", refunds))
        self.assertIn('href="ai-visibility-check.html">AI visibility check</a>', refunds)


if __name__ == "__main__":
    unittest.main()
