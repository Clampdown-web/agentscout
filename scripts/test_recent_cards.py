#!/usr/bin/env python3
"""Homepage Recently added cards keep the heart clear of the text on every listing."""
from __future__ import annotations

import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name: str) -> str:
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


class RecentCardCssTest(unittest.TestCase):
    def test_shared_card_rules_reserve_the_heart_column(self):
        styles = read("styles.css")
        home = read("home-mobile.css")
        critical = read("home-critical.css")
        for name, text in (("styles.css", styles), ("home-mobile.css", home)):
            self.assertIn("body.home #recent .rcard.hashrt{grid-template-columns:44px minmax(0,1fr) 40px}", text, name)
            self.assertIn("body.home #recent .rcard.hashrt>.save.heart{position:relative", text, name)
            self.assertIn("grid-column:3", text, name)
            self.assertIn(
                "body.home #recent .rcard p,body.home #mcp-rows .mtool p{grid-column:2;margin:0;min-width:0;max-width:100%",
                text,
                name,
            )
        self.assertIn(".b.new{color:var(--accent);background:var(--accent-soft);border-color:var(--accent)}", styles)
        self.assertIn(".b.new{color:var(--accent);background:var(--accent-soft);border-color:var(--accent)}", critical)
        self.assertNotIn(".b.new{color:var(--text);background:var(--card);border-color:var(--text)}", styles)
        self.assertIn("body.home .layout .mainc section>.wrap{max-width:none;padding-left:0;padding-right:0}", styles)
        self.assertIn(".card.hashrt{padding-right:56px}", styles)
        card = read("build_recent.py")
        self.assertIn('<a class="card rcard"', card)
        self.assertIn('class=\\"b new\\">New</span>', card)


if __name__ == "__main__":
    unittest.main()
