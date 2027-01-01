#!/usr/bin/env python3
"""Homepage news sidebar stays beside the main column on wide screens."""
from __future__ import annotations

import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class HomeSidebarCssTest(unittest.TestCase):
    def test_sidebar_sticks_under_the_header_on_wide_screens(self):
        with open(os.path.join(ROOT, "styles.css"), encoding="utf-8") as fh:
            styles = fh.read()
        self.assertIn(".layout>.side{position:sticky;top:119px;align-self:start;max-height:calc(100dvh - 177px);overflow:auto}", styles)
        self.assertIn(".news.sticky{position:static;max-height:none;overflow:visible}", styles)
        self.assertIn("@media(min-width:1100px) and (max-height:579px)", styles)
        self.assertIn("@media(max-width:1099px){.side{padding:0 24px 32px;max-width:1100px;margin:0 auto}.news.sticky{position:static}}", styles)


if __name__ == "__main__":
    unittest.main()
