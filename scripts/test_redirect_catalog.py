#!/usr/bin/env python3
"""A tool still in tools.json must not be turned into a redirect stub."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import build_redirects


class CatalogRedirectTests(unittest.TestCase):
    def setUp(self) -> None:
        self._cwd = os.getcwd()
        os.chdir(ROOT)

    def tearDown(self) -> None:
        os.chdir(self._cwd)

    def test_catalog_listings_are_removed_from_the_redirect_map(self) -> None:
        mapped = {
            "tools/omnigate.html": "leaderboard/",
            "tools/nest-pixel.html": "leaderboard/",
            "best/old.html": "best/",
        }
        cleaned = build_redirects.drop_catalog_redirects(dict(mapped), {"omnigate", "nest-pixel"})
        self.assertNotIn("tools/omnigate.html", cleaned)
        self.assertNotIn("tools/nest-pixel.html", cleaned)
        self.assertEqual(cleaned["best/old.html"], "best/")
        self.assertFalse(build_redirects.is_catalog_tool_page("best/old.html", {"omnigate"}))

    def test_omnigate_and_nest_pixel_are_in_the_catalog(self) -> None:
        slugs = build_redirects.catalog_slugs()
        self.assertIn("omnigate", slugs)
        self.assertIn("nest-pixel", slugs)


if __name__ == "__main__":
    unittest.main()
