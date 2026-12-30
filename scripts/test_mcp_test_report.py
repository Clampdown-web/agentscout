#!/usr/bin/env python3
"""MCP test report product: regular prices, private sample, and regular Stripe links."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "report-kit"))
sys.path.insert(0, str(ROOT / "tools" / "report-kit" / "harness"))

import catalog  # noqa: E402
from redact import redact_obj, redact_text  # noqa: E402

PRICES = json.loads((ROOT / "data" / "mcp_test_report.json").read_text(encoding="utf-8"))
TOKEN = PRICES["sample_slug"]
PROMO_LINKS = (
    "https://buy.stripe.com/14A4gA0uD6lp8gZbHJe7m0g",
    "https://buy.stripe.com/14A4gAdhpeRV2WFaDFe7m0i",
    "https://buy.stripe.com/bJe8wQ2CL39d0Ox8vxe7m0k",
)


class PriceConfigTest(unittest.TestCase):
    def test_sell_flag_selects_the_regular_links(self):
        self.assertEqual(PRICES["sell"], "full")
        self.assertGreaterEqual(len(TOKEN), 24)
        ids = [row["id"] for row in PRICES["products"]]
        self.assertEqual(ids, ["mcp-server-test", "ai-visibility", "bundle"])
        for row in PRICES["products"]:
            self.assertTrue(row["checkout_url"].startswith("https://buy.stripe.com/"))
            self.assertNotIn("intro", row)
            self.assertNotIn("intro_checkout_url", row)
            price, url = catalog.selling(row, PRICES)
            self.assertEqual(price, row["price"])
            self.assertEqual(url, row["checkout_url"])

    def test_product_page_uses_regular_buttons_and_the_pay_note(self):
        page = (ROOT / "mcp-test-report.html").read_text(encoding="utf-8")
        shown = [row for row in PRICES["products"] if row.get("on_page")]
        hidden = [row for row in PRICES["products"] if not row.get("on_page")]
        self.assertEqual([row["id"] for row in shown], ["mcp-server-test", "bundle"])
        for row in shown:
            price, url = catalog.selling(row, PRICES)
            self.assertIn(url, page)
            self.assertIn(f">${price}<", page)
        for row in hidden:
            self.assertNotIn(row["checkout_url"], page)
        for promo in PROMO_LINKS:
            self.assertNotIn(promo, page)
        self.assertNotIn("$79", page)
        self.assertNotIn("$119", page)
        self.assertNotIn("Intro price", page)
        self.assertNotIn("December 31", page)
        self.assertNotIn('<s class="was">', page)
        self.assertEqual(page.count('class="paynote"'), len(shown))
        self.assertIn("Refund policy", page)
        self.assertIn('href="refunds.html"', page)
        self.assertIn("Questions? Email support@agentscouthq.com", page)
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
        self.assertIn("within 2 business days", page)
        self.assertNotIn("noindex", page[:2500])
        self.assertIn("styles.css?v=", page)
        self.assertIn("mcp-test-report.css?v=", page)

    def test_private_sample_is_noindex_and_absent_from_the_sitemap(self):
        report = ROOT / "r" / TOKEN / "index.html"
        pdf = ROOT / "r" / TOKEN / "report.pdf"
        self.assertTrue(report.is_file())
        self.assertTrue(pdf.is_file())
        html = report.read_text(encoding="utf-8")
        self.assertIn('content="noindex, nofollow"', html)
        self.assertIn('http-equiv="Content-Security-Policy"', html)
        self.assertIn("default-src 'self'", html)
        self.assertGreaterEqual(len(re.findall(r'class="sheet\b', html)), 9)
        self.assertIn("evidence.json", html)
        pages = list((ROOT / "assets" / "mcp-report" / "previews").glob("page-*.png"))
        self.assertEqual(len(pages), len(re.findall(r'class="sheet\b', html)))
        sitemap = "".join(p.read_text(encoding="utf-8") for p in sorted(ROOT.glob("sitemap*.xml")))  # Dec 10 split: index + section files
        self.assertNotIn(f"/r/{TOKEN}", sitemap)
        self.assertNotIn("/r/", sitemap)
        self.assertIn("https://agentscouthq.com/mcp-test-report.html", sitemap)
        headers = (ROOT / "_headers").read_text(encoding="utf-8")
        self.assertIn("X-Robots-Tag: noindex, nofollow", headers)
        self.assertIn("Content-Security-Policy:", headers)
        # Public pages may link the two samples. They may not link any other /r/ path.
        visibility = json.loads((ROOT / "data" / "ai_visibility_check.json").read_text(encoding="utf-8"))
        linked = set(re.findall(r'href="(?:\.\./)*r/([^"/]+)/', "\n".join(
            p.read_text(encoding="utf-8", errors="ignore")
            for p in ROOT.glob("*.html")
        )))
        self.assertEqual(linked, {TOKEN, visibility["sample_slug"]})

    def test_catalog_lists_the_report_and_the_bundle_at_the_regular_price(self):
        products = json.loads((ROOT / "api" / "products.json").read_text(encoding="utf-8"))
        acp = json.loads((ROOT / ".well-known" / "acp.json").read_text(encoding="utf-8"))
        snap = json.loads((ROOT / "cloudflare-mcp-worker" / "products_snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(products, acp)
        self.assertEqual(products, snap)
        rows = {row["id"]: row for row in products["reports"]}
        self.assertEqual(set(rows), {"mcp-server-test", "ai-visibility", "bundle"})
        self.assertEqual(rows["mcp-server-test"]["price_usd"], 19)
        self.assertEqual(rows["ai-visibility"]["price_usd"], 29)
        self.assertEqual(rows["bundle"]["price_usd"], 39)
        for row in catalog.catalog_entries(PRICES):
            self.assertEqual(rows[row["id"]]["checkout_url"], row["checkout_url"])
            self.assertEqual(rows[row["id"]]["price_usd"], row["price_usd"])
            self.assertEqual(rows[row["id"]]["checkout_url"], rows[row["id"]]["checkout_url_regular"])
            self.assertNotIn("intro_price_usd", rows[row["id"]])
            self.assertNotIn("intro_checkout_url", rows[row["id"]])
            self.assertEqual(rows[row["id"]]["delivery_promise"], "Delivered within 2 business days")

    def test_refunds_keep_the_eu_line_and_name_the_reports(self):
        text = (ROOT / "refunds.html").read_text(encoding="utf-8")
        self.assertIn(
            "By the pay buttons, you agree that delivery starts right away. If you are in the EU or the UK, that agreement ends the 14-day right to cancel.",
            text,
        )
        self.assertIn("MCP server test reports and AI visibility checks", re.sub(r"<[^>]+>", "", text))
        self.assertIn("What is the refund for an MCP server test report, an AI visibility check, or the bundle?", text)
        for row in PRICES["products"]:
            self.assertIn(f'${row["price"]}', text)
        self.assertNotIn("$79", text)
        self.assertNotIn("$119", text)
        self.assertNotIn("intro", text.lower())
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('<p class="svc-price"><b>$19</b></p>', home)
        self.assertIn('<p class="svc-price"><b>$29</b></p>', home)
        self.assertIn("Both reports: <b>$39</b>.", home)
        self.assertNotIn("<s>$19</s>", home)
        self.assertNotIn("<s>$29</s>", home)
        self.assertNotIn("<s>$39</s>", home)
        self.assertNotIn("<s>$99</s>", home)
        self.assertNotIn("<s>$149</s>", home)

    def test_harness_redacts_session_tokens(self):
        # A fixed stand-in, not a credential. The redactor must remove it before print or save.
        marker = "example-session-value"
        payload = {
            "response_headers": {"mcp-session-id": marker},
            "raw_preview": f"hello {marker} bearer {marker}",
            "note": "Authorization: Bearer " + marker,
        }
        cleaned = redact_obj(payload, (marker,))
        blob = json.dumps(cleaned)
        self.assertNotIn(marker, blob)
        self.assertIn("[redacted]", blob)
        self.assertNotIn(marker, redact_text(f"session={marker}", (marker,)))


if __name__ == "__main__":
    unittest.main()
