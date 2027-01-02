#!/usr/bin/env python3
"""The weekly launch board must list every tool added in that Pacific week."""
from __future__ import annotations

import datetime
import json
import os
import re
import sys
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PT = ZoneInfo("America/Los_Angeles")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def week_span(day: datetime.date):
    start = day - datetime.timedelta(days=day.weekday())
    end = start + datetime.timedelta(days=6)
    iso = start.isocalendar()
    return start, end, f"{iso.year}-w{iso.week:02d}"


def _w53_rows():
    tools = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
    start, end, wid = week_span(datetime.date(2026, 12, 28))
    rows = [
        x
        for x in tools
        if not x.get("seed")
        and not x.get("catalog_only")
        and start.isoformat() <= (x.get("added") or "") <= end.isoformat()
    ]
    return rows, start, end, wid


class LaunchBoardTest(unittest.TestCase):
    def setUp(self):
        self._cwd = os.getcwd()
        os.chdir(ROOT)

    def tearDown(self):
        os.chdir(self._cwd)

    def test_morning_build_rebuilds_launch_pages(self):
        text = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertIn("build_growth.launches(t)", text)

    def test_current_week_archive_lists_every_added_tool(self):
        tools = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
        start, end, wid = week_span(datetime.datetime.now(PT).date())
        expected = {
            x["slug"]
            for x in tools
            if not x.get("seed")
            and not x.get("catalog_only")
            and start.isoformat() <= (x.get("added") or "") <= end.isoformat()
        }
        page = (ROOT / "launches" / f"{wid}.html").read_text(encoding="utf-8")
        # A heavy week splits onto launches/<week>-page-N.html. Every added tool
        # still has to appear on the archive, including those follow-on pages.
        found = set(re.findall(r'data-slug="([^"]+)"', page))
        n = 2
        while True:
            extra_page = ROOT / "launches" / f"{wid}-page-{n}.html"
            if not extra_page.is_file():
                break
            found.update(re.findall(r'data-slug="([^"]+)"', extra_page.read_text(encoding="utf-8")))
            n += 1
        missing = sorted(expected - found)
        extra = sorted(found - expected)
        self.assertEqual(missing, [], f"{wid} is missing tools added this week: {missing[:12]}")
        self.assertEqual(extra, [], f"{wid} lists tools that were not added this week: {extra[:12]}")
        self.assertIn(f"<b>{len(expected)}</b><span> tools this week</span>", page)
        self.assertIn("Never paid.", page)

    def test_w53_ranks_by_listing_page_views(self):
        import build_growth as G

        rows, start, end, wid = _w53_rows()
        views = json.loads((ROOT / "data" / "launch-views" / f"{wid}.json").read_text(encoding="utf-8"))["views"]
        scored, signals, _use_stars, _use_bay, use_views = G.score_week(rows, start, end)
        self.assertTrue(signals["page_views"]["available"])
        self.assertTrue(use_views)
        self.assertIn("listing page views", G.RANK_NOTE)
        self.assertIn("Never paid.", G.RANK_NOTE)
        self.assertNotIn("Page views are left out", G.RANK_NOTE)

        expected = sorted(
            rows,
            key=lambda x: (
                -((views.get(x["slug"]) or {}).get("views") or 0),
                -((views.get(x["slug"]) or {}).get("visits") or 0),
                (x.get("name") or "").lower(),
            ),
        )
        self.assertEqual([r["slug"] for r in scored], [x["slug"] for x in expected])
        self.assertEqual(scored[0]["slug"], "passport-architect-mcp")
        self.assertEqual(scored[0]["page_views"], 35)
        self.assertEqual(scored[1]["slug"], "worktrail")
        self.assertEqual(scored[1]["page_views"], 11)

        by_slug = {r["slug"]: r for r in scored}
        altus = next(x for x in rows if x["slug"] == "altus-cafe")
        self.assertTrue(G.paid(altus))
        self.assertEqual(by_slug["altus-cafe"]["page_views"], 3)
        altus_rank = next(i for i, r in enumerate(scored, 1) if r["slug"] == "altus-cafe")
        richer = [r for r in scored if r["page_views"] > 3]
        self.assertTrue(richer)
        self.assertGreater(altus_rank, len(richer))

        page = (ROOT / "launches" / f"{wid}.html").read_text(encoding="utf-8")
        found = re.findall(r'data-slug="([^"]+)"', page)
        self.assertEqual(found[:10], [r["slug"] for r in scored[:10]])
        self.assertIn("listing page views", page)
        self.assertIn("Never paid.", page)
        altus_card = re.search(
            r'data-slug="altus-cafe".*?</li>',
            page,
            flags=re.S,
        )
        self.assertIsNotNone(altus_card)
        self.assertIn("Fast-Track", altus_card.group(0))

    def test_w53_pages_keep_consent_scripts_and_pagefind(self):
        for name in ("2026-w53.html", "index.html"):
            page = (ROOT / "launches" / name).read_text(encoding="utf-8")
            self.assertIn('class="as-bar"', page, name)
            self.assertIn("Accept all", page, name)
            self.assertIn("Reject all", page, name)
            self.assertIn("Customize", page, name)
            self.assertIn('consent.js?v=', page, name)
            self.assertIn('track.js?v=', page, name)
            self.assertIn('<span id="pfm" hidden>', page, name)
            self.assertIn('data-pagefind-filter="type:Pages"', page, name)
            self.assertIn('data-pagefind-sort="date:', page, name)
            self.assertIn('data-pagefind-meta="type:Pages"', page, name)

    def test_stamp_launch_chrome_restores_consent_and_pagefind(self):
        import build_growth as G

        paths = [ROOT / "launches" / "2026-w53.html", ROOT / "launches" / "index.html"]
        originals = {path: path.read_text(encoding="utf-8") for path in paths}
        try:
            for path, original in originals.items():
                stripped = original.replace(
                    re.search(r'<div class="as-bar".*?</div></div>', original, flags=re.S).group(0),
                    "",
                    1,
                )
                stripped = re.sub(r'<script defer src="[^"]*consent\.js\?v=\d+"></script>', "", stripped)
                stripped = re.sub(r'<script defer src="[^"]*track\.js\?v=\d+"></script>', "", stripped)
                stripped = re.sub(r'<span id="pfm" hidden>.*?</span></span>', "", stripped, count=1)
                path.write_text(stripped, encoding="utf-8")
            G.stamp_launch_chrome(["2026-w53"])
            for path in paths:
                restored = path.read_text(encoding="utf-8")
                self.assertIn('class="as-bar"', restored, path.name)
                self.assertIn("consent.js?v=", restored, path.name)
                self.assertIn("track.js?v=", restored, path.name)
                self.assertIn('<span id="pfm" hidden>', restored, path.name)
        finally:
            for path, original in originals.items():
                path.write_text(original, encoding="utf-8")

    def test_missing_launch_views_file_counts_as_zero(self):
        import build_growth as G

        start, end, wid = week_span(datetime.date(2026, 12, 21))
        self.assertEqual(wid, "2026-w52")
        self.assertFalse((ROOT / "data" / "launch-views" / f"{wid}.json").exists())
        tools = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
        rows = [
            x
            for x in tools
            if not x.get("seed")
            and not x.get("catalog_only")
            and start.isoformat() <= (x.get("added") or "") <= end.isoformat()
        ]
        scored, signals, _use_stars, _use_bay, use_views = G.score_week(rows, start, end)
        self.assertFalse(signals["page_views"]["available"])
        self.assertFalse(use_views)
        self.assertTrue(scored)
        self.assertTrue(all(r["page_views"] == 0 and r["visits"] == 0 for r in scored))
        self.assertEqual(G.load_launch_views(wid), {})


if __name__ == "__main__":
    unittest.main()
