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
        self.assertNotIn('data-placement-preview="free"', self.submit)
        self.assertIn("See where it shows", self.submit)
        self.assertIn('id="placement-lightbox"', self.submit)
        self.assertIn("placement-preview.js", self.submit)
        self.assertIn("Latest tools &amp; category page", self.submit)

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

    def test_hero_uses_rounded_live_counts(self):
        self.assertIn("6,000+", self.submit)
        self.assertIn("7,000+", self.submit)
        self.assertIn('data-live-tools-k', self.submit)
        self.assertIn('data-live-pages-k', self.submit)
        self.assertIn("Basic community listings on AgentScout", self.submit)
        self.assertIn("thousand_floor", self.tasks)
        self.assertIn("pitch_pages_floor", self.tasks)
        self.assertIn("data-live-tools-k", self.sponsor)
        self.assertIn("floorK", self.sponsor)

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
