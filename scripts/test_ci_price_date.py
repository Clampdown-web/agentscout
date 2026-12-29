#!/usr/bin/env python3
"""Comparison-table price-check line uses competitor_listing_prices.json checked_on.

The footnote must read like "Prices checked November 5, 2026, may change."
with a full month name and no leading zero on the day. The daily build date
must not replace the stored competitor check date.
"""
from __future__ import annotations

import datetime
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class PriceCheckDateTest(unittest.TestCase):
    def test_format_has_full_month_and_unpadded_day(self):
        import sys
        sys.path.insert(0, str(ROOT))
        import build_ci

        self.assertEqual(
            build_ci.price_check_day(datetime.date(2026, 12, 28)),
            "December 28, 2026",
        )
        self.assertEqual(
            build_ci.price_check_day(datetime.date(2026, 12, 8)),
            "December 8, 2026",
        )

    def test_cmp_table_uses_checked_on_not_pacific_today(self):
        import sys
        sys.path.insert(0, str(ROOT))
        import build_ci

        with patch.object(build_ci.pacific, "today", return_value=datetime.date(2026, 12, 28)):
            html = build_ci.cmp_table()
        self.assertIn("Prices checked November 5, 2026, may change.", html)
        self.assertNotIn("Prices checked December 28, 2026, may change.", html)
        self.assertNotIn("Nov 2026", html)
        self.assertNotIn("November 2026", html)

    def test_price_check_day_reads_checked_on_from_the_file(self):
        import sys
        sys.path.insert(0, str(ROOT))
        import build_ci

        self.assertEqual(build_ci.price_check_day(), "November 5, 2026")


if __name__ == "__main__":
    unittest.main()
