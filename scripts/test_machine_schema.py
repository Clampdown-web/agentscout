#!/usr/bin/env python3
"""Product, Article, and ItemList JSON-LD stay valid and truthful."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys_path_inserted = False
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import build_machine_schema as schema


def graphs(html):
    out = []
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S):
        out.append(json.loads(raw))
    return out


def nodes_of(html):
    found = []
    for data in graphs(html):
        if isinstance(data, dict) and isinstance(data.get("@graph"), list):
            found.extend(n for n in data["@graph"] if isinstance(n, dict))
        elif isinstance(data, dict):
            found.append(data)
    return found


def types_of(html):
    types = []
    for node in nodes_of(html):
        current = node.get("@type")
        if isinstance(current, list):
            types.extend(current)
        elif current:
            types.append(current)
        about = node.get("about")
        if isinstance(about, dict) and about.get("@type"):
            types.append(about["@type"])
    return types


class MachineSchemaTests(unittest.TestCase):
    def test_example_tool_pages_have_product(self):
        for slug in ("codexbar", "orke", "monocode", "goose", "mcp", "page-agent", "aniq-ui-template-catalogue"):
            html = (ROOT / "tools" / f"{slug}.html").read_text(encoding="utf-8")
            types = types_of(html)
            self.assertIn("Product", types, slug)
            self.assertIn("SoftwareApplication", types, slug)
            self.assertIn("FAQPage", types, slug)
            self.assertIn("BreadcrumbList", types, slug)
            product = next(n for n in nodes_of(html) if n.get("@type") == "Product")
            self.assertTrue(product.get("name"), slug)
            self.assertTrue(product.get("description"), slug)
            self.assertTrue(str(product.get("image", "")).startswith("https://"), slug)
            offers = product.get("offers")
            if offers:
                rows = offers if isinstance(offers, list) else [offers]
                for offer in rows:
                    self.assertEqual(offer.get("@type"), "Offer")
                    self.assertIn("availability", offer)
                    self.assertNotIn("aggregateRating", product)
                    self.assertNotIn("review", product)

    def test_free_tool_offer_is_zero(self):
        html = (ROOT / "tools" / "codexbar.html").read_text(encoding="utf-8")
        product = next(n for n in nodes_of(html) if n.get("@type") == "Product")
        offers = product["offers"]
        offer = offers[0] if isinstance(offers, list) else offers
        self.assertEqual(str(offer["price"]), "0")
        self.assertEqual(offer["priceCurrency"], "USD")

    def test_unverified_price_is_not_invented(self):
        html = (ROOT / "tools" / "aniq-ui-template-catalogue.html").read_text(encoding="utf-8")
        product = next(n for n in nodes_of(html) if n.get("@type") == "Product")
        offers = product.get("offers")
        if offers:
            rows = offers if isinstance(offers, list) else [offers]
            for offer in rows:
                self.assertNotEqual(str(offer.get("price", "")), "9.99")
                if "price" in offer:
                    self.assertRegex(str(offer["price"]), r"^\d+(\.\d+)?$")

    def test_catalogue_tool_has_itemlist(self):
        html = (ROOT / "tools" / "aniq-ui-template-catalogue.html").read_text(encoding="utf-8")
        item_list = next(n for n in nodes_of(html) if n.get("@type") == "ItemList")
        items = item_list["itemListElement"]
        self.assertGreaterEqual(len(items), 1)
        self.assertEqual(item_list["numberOfItems"], len(items))
        for i, item in enumerate(items, 1):
            self.assertEqual(item["@type"], "ListItem")
            self.assertEqual(item["position"], i)
            self.assertTrue(item.get("url"))
            self.assertTrue(item.get("name"))

    def test_task_and_guide_articles(self):
        pages = [
            ROOT / "tasks" / "connecting-tools-mcp.html",
            ROOT / "tasks" / "open-source-image-generation.html",
            ROOT / "tasks" / "writing-code-agent-memory.html",
            ROOT / "tasks" / "reading-papers.html",
            ROOT / "guides" / "how-to-automate-workflows-with-ai-agents.html",
            ROOT / "tools" / "page-agent.html",
        ]
        for path in pages:
            html = path.read_text(encoding="utf-8")
            article = next(n for n in nodes_of(html) if n.get("@type") == "Article")
            self.assertTrue(article.get("headline"), path.name)
            self.assertEqual(article["author"]["name"], "AgentScout")
            self.assertEqual(article["publisher"]["name"], "AgentScout")
            self.assertRegex(article["datePublished"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertRegex(article["dateModified"], r"^\d{4}-\d{2}-\d{2}$")
            blob = json.dumps(article)
            self.assertNotIn("@clampdown", blob)
            self.assertNotIn("clampdown19", blob)

    def _tool(self, slug):
        rows = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
        return next(row for row in rows if row.get("slug") == slug)

    def _product_from_catalog(self, slug):
        tool = self._tool(slug)
        return schema.product_node(tool, {}, "")

    def test_paid_only_freemium_is_not_zero(self):
        for slug, expected in (("agents24x7", "10"), ("nowah", "24.99"), ("ugcfy-ai", "59")):
            product = self._product_from_catalog(slug)
            offers = product["offers"]
            offer = offers[0] if isinstance(offers, list) else offers
            self.assertNotEqual(str(offer["price"]), "0", slug)
            self.assertEqual(str(offer["price"]), expected, slug)
            self.assertIs(product.get("isAccessibleForFree"), False, slug)

    def test_trial_only_freemium_is_not_zero(self):
        for slug, expected in (
            ("bolts-ai", "19"),
            ("filterpixel", "14.99"),
            ("let-s-enhance", "9"),
            ("predis-ai", "40"),
            ("wellsaid", "10"),
            ("staticbox", "5"),
            ("eney", "14.99"),
        ):
            product = self._product_from_catalog(slug)
            offers = product.get("offers")
            self.assertTrue(offers, slug)
            offer = offers[0] if isinstance(offers, list) else offers
            self.assertNotEqual(str(offer["price"]), "0", slug)
            self.assertEqual(str(offer["price"]), expected, slug)
            self.assertIsNot(product.get("isAccessibleForFree"), True, slug)

    def test_sml_swapgate_omits_uncollected_zero_fee(self):
        product = self._product_from_catalog("sml-swapgate")
        self.assertNotIn("offers", product)
        self.assertIsNot(product.get("isAccessibleForFree"), True)

    def test_free_credit_amounts_are_not_product_prices(self):
        for slug in ("extend-mcp", "bowmark", "desearch", "openany", "vectoree", "wavespeed-mcp"):
            product = self._product_from_catalog(slug)
            offers = product.get("offers")
            if not offers:
                continue
            rows = offers if isinstance(offers, list) else [offers]
            prices = {str(row.get("price")) for row in rows}
            self.assertNotIn("100", prices, slug)
            self.assertNotIn("10", prices, slug)
            self.assertNotIn("5", prices, slug)
            self.assertNotIn("3", prices, slug)
            self.assertNotIn("1", prices, slug)
            self.assertNotIn("0.50", prices, slug)
        superagnt = self._product_from_catalog("superagnt")
        offer = superagnt["offers"][0] if isinstance(superagnt["offers"], list) else superagnt["offers"]
        self.assertEqual(str(offer["price"]), "49")
        self.assertNotEqual(str(offer["price"]), "3")
        opencomputer = self._product_from_catalog("opencomputer")
        offer = opencomputer["offers"][0] if isinstance(opencomputer["offers"], list) else opencomputer["offers"]
        self.assertEqual(str(offer["price"]), "20")
        self.assertNotEqual(str(offer["price"]), "10")

    def test_all_jsonld_parses(self):
        paths = list((ROOT / "tools").glob("*.html"))
        paths += list((ROOT / "tasks").glob("*.html"))
        paths += list((ROOT / "guides").glob("*.html"))
        bad = []
        for path in paths:
            html = path.read_text(encoding="utf-8")
            for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S):
                try:
                    json.loads(raw)
                except Exception as exc:
                    bad.append(f"{path}: {exc}")
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
