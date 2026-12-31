#!/usr/bin/env python3
"""Paid packages on submit.html open the owner-approved placement maps."""
from __future__ import annotations

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class PlacementPreviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.submit = (ROOT / "submit.html").read_text(encoding="utf-8")
        cls.sponsor = (ROOT / "build_sponsor.py").read_text(encoding="utf-8")
        cls.tasks = (ROOT / "build_tasks.py").read_text(encoding="utf-8")
        cls.js = (ROOT / "placement-preview.js").read_text(encoding="utf-8")

    def test_paid_packages_have_preview_buttons(self):
        self.assertEqual(self.submit.count('data-placement-preview="fast_29"'), 1)
        self.assertEqual(self.submit.count('data-placement-preview="featured_49"'), 1)
        self.assertEqual(self.submit.count('data-placement-preview="sponsor_99"'), 1)
        self.assertEqual(self.submit.count('data-placement-preview="rail_39"'), 1)
        self.assertEqual(self.submit.count('data-placement-preview="sidespot_59"'), 1)
        self.assertIn('id="tier-sidespot"', self.submit)
        self.assertIn("https://buy.stripe.com/5kQ4gAa5d5hlcxf9zBe7m0E", self.submit)
        self.assertIn("https://buy.stripe.com/bJe9AUgtBh03gNvdPRe7m0F", self.submit)
        self.assertNotIn('data-placement-preview="free"', self.submit)
        self.assertIn("See where it shows", self.submit)
        self.assertIn('id="placement-lightbox"', self.submit)
        self.assertIn("placement-preview.js", self.submit)
        self.assertIn("Latest tools &amp; category page", self.submit)
        self.assertIn("background:var(--card);color:var(--text);border:1px solid var(--line)", self.submit)
        self.assertNotIn(".plb-dialog{position:relative;z-index:1;display:flex;flex-direction:column;width:min(960px,100%);max-height:min(92vh,100%);background:#0B0D14", self.submit)

    def test_maps_are_local_and_csp_stays_same_origin(self):
        for name in (
            "placement-overview-homepage.webp",
            "placement-new-and-category.webp",
            "thumb-homepage.webp",
            "thumb-latest.webp",
        ):
            path = ROOT / "assets" / "placement-previews" / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 1000)
        self.assertIn("assets/placement-previews/placement-overview-homepage.webp", self.js)
        self.assertIn("Escape", self.js)
        self.assertIn("aria-modal", self.submit)

    def test_hero_uses_exact_live_counts(self):
        self.assertNotIn("6,000+", self.submit)
        self.assertNotIn("7,000+", self.submit)
        self.assertIn('data-live-tools', self.submit)
        self.assertIn('data-live-pages', self.submit)
        self.assertIn("List your AI agent tool or MCP server on AgentScout.", self.submit)
        self.assertIn('class="quick-answer submit-pkgs"', self.submit)
        self.assertIn('href="#tier-free"', self.submit)
        self.assertIn('href="#tier-fast-track"', self.submit)
        self.assertIn('href="#tier-category-pin"', self.submit)
        self.assertIn('href="#rail-slots"', self.submit)
        self.assertIn('href="#tier-sponsor"', self.submit)
        self.assertIn("tools_exact", self.tasks)
        self.assertIn("pages_exact", self.tasks)
        self.assertNotIn("thousand_floor", self.tasks)
        self.assertNotIn("floorK", self.sponsor)
        self.assertIn("data-live-tools-k", self.sponsor)

    def test_existing_submit_controls_remain(self):
        for needle in (
            'id="sf"',
            'id="sf-turnstile"',
            "buy.stripe.com/3cIaEY6T15hlfJr135e7m0e",
            "X Money",
            "30-day review",
            'id="tier-free"',
            'id="tier-fast-track"',
            'id="tier-category-pin"',
            'id="tier-sponsor"',
            'id="sponsor-rail"',
        ):
            self.assertIn(needle, self.submit)


if __name__ == "__main__":
    unittest.main()
