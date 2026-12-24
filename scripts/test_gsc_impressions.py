#!/usr/bin/env python3
"""Missing daily-snapshot GSC data must not reuse a stale gsc_impressions_7d.

Run: python3 scripts/test_gsc_impressions.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import build_counts  # noqa: E402


STALE = 8210


class GscImpressionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.getcwd()
        os.chdir(self.tmp.name)
        os.makedirs("api")
        os.makedirs("data")
        self._write_json(
            "api/metrics.json",
            {
                "gsc_impressions_7d": STALE,
                "pageviews_7d": 100,
                "pageviews_30d": 200,
                "weekly_page_views": 100,
                "weekly_visitors_ga4": 10,
                "weekly_external_arrivals": 5,
                "active_users_30d": 8,
            },
        )
        self._write_json("data/cloudflare_traffic.json", {})
        self._write_json(
            "data/site_counts.json",
            {
                "tools": 1,
                "mcp_servers": 1,
                "categories": 1,
                "bot_templates": 1,
                "pages_sitemap": 1,
                "free_tools": 1,
                "free_categories": 1,
                "catalog_only": 0,
                "followers": {"clampdown19": 1, "agentscouthq": 1, "combined": 2},
            },
        )

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def _write_json(self, path, payload):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def _analytics(self, snapshots):
        real_exists = os.path.exists

        def fake_glob(pattern, *args, **kwargs):
            if "daily-traffic" in str(pattern) and "snapshot.json" in str(pattern):
                return list(snapshots)
            return []

        def fake_exists(path):
            if str(path).startswith("/workspace/"):
                return False
            return real_exists(path)

        with mock.patch("glob.glob", side_effect=fake_glob), mock.patch("os.path.exists", side_effect=fake_exists):
            return build_counts.analytics()

    def test_missing_snapshot_does_not_reuse_stale_metrics(self):
        got = self._analytics([])
        self.assertIsNone(got["gsc_impressions_7d"])
        self.assertNotEqual(got["gsc_impressions_7d"], STALE)

    def test_snapshot_without_gsc_does_not_reuse_stale_metrics(self):
        snap = os.path.join(self.tmp.name, "2026-12-23-snapshot.json")
        self._write_json(snap, {"ga4": {"7d": {"screenPageViews": 12, "activeUsers": 3}}})
        got = self._analytics([snap])
        self.assertIsNone(got["gsc_impressions_7d"])

    def test_fresh_snapshot_figure_is_published(self):
        snap = os.path.join(self.tmp.name, "2026-12-23-snapshot.json")
        self._write_json(snap, {"gsc": {"7d": {"impressions": 1502}}})
        got = self._analytics([snap])
        self.assertEqual(got["gsc_impressions_7d"], 1502)

    def test_zero_impressions_are_kept(self):
        snap = os.path.join(self.tmp.name, "2026-12-23-snapshot.json")
        self._write_json(snap, {"gsc_7d_impressions": 0})
        got = self._analytics([snap])
        self.assertEqual(got["gsc_impressions_7d"], 0)

    def test_mirror_writes_null_instead_of_stale_or_zero(self):
        counts = build_counts.load()
        metrics = json.load(open("api/metrics.json", encoding="utf-8"))
        with mock.patch.object(
            build_counts,
            "analytics",
            return_value={
                "pageviews_7d": 100,
                "weekly_page_views": 100,
                "pageviews_30d": 200,
                "weekly_visitors_ga4": 10,
                "weekly_external_arrivals": 5,
                "active_users_30d": 8,
                "gsc_impressions_7d": None,
            },
        ):
            build_counts.mirror_site_metrics(counts, metrics)
        mirrored = json.load(open("data/site_metrics.json", encoding="utf-8"))
        self.assertIsNone(mirrored["gsc_impressions_7d"])
        self.assertIsNone(mirrored["gsc_7d_impressions"])
        self.assertNotEqual(mirrored["gsc_impressions_7d"], STALE)
        self.assertNotEqual(mirrored["gsc_impressions_7d"], 0)


if __name__ == "__main__":
    unittest.main()
