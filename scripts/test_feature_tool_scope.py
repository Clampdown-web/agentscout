#!/usr/bin/env python3
"""feature_tool.py writes $15 Fast-Track scope as new + category and resolves +7d."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import feature_tool  # noqa: E402


class FeatureToolScopeTest(unittest.TestCase):
    def test_paid_fast_track_defaults_to_new_and_category(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cwd = os.getcwd()
        os.chdir(tmp.name)
        self.addCleanup(lambda: os.chdir(cwd))
        json.dump([{"slug": "alpha-mcp", "category": "MCP servers"}], open("tools.json", "w"))
        json.dump([], open("featured.json", "w"))
        with mock.patch("subprocess.run"):
            feature_tool.main(["add", "alpha-mcp", "--reason=paid", "--expires=+7d"])
        rows = json.load(open("featured.json"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["scope"], ["new", "mcp-servers"])
        self.assertRegex(rows[0]["expires"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertNotEqual(rows[0]["expires"], "+7d")

    def test_paid_49_defaults_to_homepage_new_and_category(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cwd = os.getcwd()
        os.chdir(tmp.name)
        self.addCleanup(lambda: os.chdir(cwd))
        json.dump([{"slug": "delta-pin", "category": "MCP servers"}], open("tools.json", "w"))
        json.dump([], open("featured.json", "w"))
        with mock.patch("subprocess.run"):
            feature_tool.main(["add", "delta-pin", "--reason=paid", "--amount=49"])
        rows = json.load(open("featured.json"))
        self.assertEqual(rows[0]["scope"], ["homepage", "new", "mcp-servers"])
        self.assertEqual(rows[0]["amount"], 49)

    def test_paid_99_defaults_to_homepage_new_and_category(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cwd = os.getcwd()
        os.chdir(tmp.name)
        self.addCleanup(lambda: os.chdir(cwd))
        json.dump([{"slug": "echo-sponsor", "category": "MCP servers"}], open("tools.json", "w"))
        json.dump([], open("featured.json", "w"))
        with mock.patch("subprocess.run"):
            feature_tool.main(["add", "echo-sponsor", "--reason=paid", "--amount=99"])
        rows = json.load(open("featured.json"))
        self.assertEqual(rows[0]["scope"], ["homepage", "new", "mcp-servers"])
        self.assertEqual(rows[0]["amount"], 99)

    def test_bundled_39_and_59_stay_on_fast_track_scope(self):
        repo = os.getcwd()
        self.addCleanup(lambda: os.chdir(repo))
        for amount, slug in ((39, "rail-boost"), (59, "side-boost")):
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            os.chdir(tmp.name)
            json.dump([{"slug": slug, "category": "MCP servers"}], open("tools.json", "w"))
            json.dump([], open("featured.json", "w"))
            with mock.patch("subprocess.run"):
                feature_tool.main(["add", slug, "--reason=paid", f"--amount={amount}"])
            rows = json.load(open("featured.json"))
            self.assertEqual(rows[0]["scope"], ["new", "mcp-servers"])
            self.assertEqual(rows[0]["amount"], amount)
            os.chdir(repo)


if __name__ == "__main__":
    unittest.main()
