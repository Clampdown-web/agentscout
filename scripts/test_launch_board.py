#!/usr/bin/env python3
"""The weekly launch board must list every tool added in that Pacific week."""
from __future__ import annotations

import datetime
import json
import re
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PT = ZoneInfo("America/Los_Angeles")


def week_span(day: datetime.date):
    start = day - datetime.timedelta(days=day.weekday())
    end = start + datetime.timedelta(days=6)
    iso = start.isocalendar()
    return start, end, f"{iso.year}-w{iso.week:02d}"


class LaunchBoardTest(unittest.TestCase):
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
        found = set(re.findall(r'data-slug="([^"]+)"', page))
        missing = sorted(expected - found)
        extra = sorted(found - expected)
        self.assertEqual(missing, [], f"{wid} is missing tools added this week: {missing[:12]}")
        self.assertEqual(extra, [], f"{wid} lists tools that were not added this week: {extra[:12]}")
        self.assertIn(f"<b>{len(expected)}</b><span> tools this week</span>", page)
        self.assertIn("Never paid.", page)


if __name__ == "__main__":
    unittest.main()
