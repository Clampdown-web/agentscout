#!/usr/bin/env python3
"""Tests for build_title_brand.py: every page title keeps ' · AgentScout'.

Run from anywhere: python3 scripts/test_title_brand.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import build_title_brand as tb  # noqa: E402


class BrandTitle(unittest.TestCase):
    def test_short_title_just_gets_brand(self):
        self.assertEqual(tb.brand_title("Best AI Coding Agents (2026)", 60), "Best AI Coding Agents (2026) · AgentScout")

    def test_tool_template_keeps_brand(self):
        t = tb.brand_title("Cherry Studio: what it does, pricing and alternatives", 65)
        self.assertEqual(t, "Cherry Studio: pricing and alternatives · AgentScout")

    def test_long_name_is_trimmed_not_the_brand(self):
        long_title = "Hotel & Vacation Rental MCP - live prices & reviews across Booking, Airbnb, Vrbo: what it does, pricing and alternatives"
        for cap in (60, 65):
            out = tb.brand_title(long_title, cap)
            self.assertTrue(out.endswith(" · AgentScout"), out)
            self.assertLessEqual(len(out), cap, out)

    def test_every_branded_result_fits_and_keeps_brand(self):
        samples = [
            "Compare: Which AI Agent Is Better in 2026?",
            "LangGraph vs AutoGen: Which AI Agent Is Better in 2026?",
            "Projects Manager: Grok Bot template by Eric Zakariasson",
            "Best MCP servers for monitoring and incidents (2026): 12 ranked",
            "A" * 120,
            "Word " * 40,
        ]
        for s in samples:
            for cap in (60, 65):
                out = tb.brand_title(s.strip(), cap)
                self.assertIn("AgentScout", out)
                self.assertLessEqual(len(out), cap, out)

    def test_news_headline_cut_gets_ellipsis(self):
        out = tb.brand_title("Walmart opens Agent Gateway, an MCP server that lets approved agents shop for you", 65, ellipsis=True)
        self.assertTrue(out.endswith(" · AgentScout"))
        self.assertLessEqual(len(out), 65)

    def test_already_branded_title_unchanged(self):
        self.assertEqual(tb.brand_title("Zed: alternatives · AgentScout", 65), "Zed: alternatives · AgentScout")


class Guard(unittest.TestCase):
    def test_run_adds_brand_and_guard_passes(self):
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            try:
                Path("tools").mkdir()
                Path("tools/x.html").write_text('<title>X Tool: what it does, pricing and alternatives</title><meta property="og:title" content="X Tool: what it does, pricing and alternatives">')
                Path("best").mkdir()
                Path("best/y.html").write_text("<title>10 Best Y Alternatives (2026): Free &amp; Open-Source</title>")
                Path("data").mkdir()
                Path("data/draft.html").write_text("<title>DRAFT</title>")
                self.assertEqual(len(tb.missing()), 2)
                tb.run()
                self.assertEqual(tb.missing(), [])
                self.assertIn("<title>X Tool: what it does, pricing and alternatives · AgentScout</title>", Path("tools/x.html").read_text())
                self.assertIn('og:title" content="X Tool: what it does, pricing and alternatives · AgentScout"', Path("tools/x.html").read_text())
            finally:
                os.chdir(old)

    def test_guard_fails_build_when_title_lacks_brand(self):
        old = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            try:
                Path("tools").mkdir()
                Path("tools/x.html").write_text("<title>X</title>")
                self.assertEqual(len(tb.missing()), 1)
            finally:
                os.chdir(old)


if __name__ == "__main__":
    unittest.main()
