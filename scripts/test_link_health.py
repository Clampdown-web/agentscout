#!/usr/bin/env python3
"""Tiered link health. No network.

Proves the 3-day streak, immediate dead classification, recovery, the 14-day
hide, and the weekly slice (about 1/7, plus new tools, plus tools already failing).
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import unittest
import urllib.error
from email.message import Message
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
os.chdir(ROOT)

import check_mcp_links as chk  # noqa: E402
import link_health as lh  # noqa: E402

D0 = dt.date(2026, 12, 1)


def day(n):
    return D0 + dt.timedelta(days=n)


class _Resp:
    def __init__(self, status, body=b""):
        self.status = status
        self._body = body

    def read(self, n=-1):
        return self._body if n is None or n < 0 else self._body[:n]

    def geturl(self):
        return "https://park.example/"


def _http(url, code):
    return urllib.error.HTTPError(url, code, "status", Message(), None)


class _Opener:
    def __init__(self, table):
        self.table = table
        self.calls = []

    def __call__(self, req, timeout=None):
        ua = req.get_header("User-agent") or ""
        kind = "browser" if "Chrome" in ua else "bot"
        url = req.full_url
        self.calls.append((kind, req.get_method(), url))
        code = self.table[(kind, req.get_method(), url)]
        if isinstance(code, tuple):
            status, body = code
            if status >= 400:
                raise _http(url, status)
            return _Resp(status, body)
        if isinstance(code, BaseException):
            raise code
        if code >= 400:
            raise _http(url, code)
        return _Resp(code)


class StreakTests(unittest.TestCase):
    def test_temporary_failure_waits_for_three_consecutive_days(self):
        row = {}
        for offset in (0, 1):
            row, events = lh.apply_check(row, day(offset), "temporary", code=404, status="HTTP 404", note="HTTP 404")
            self.assertEqual(row["fail_streak"], offset + 1)
            self.assertIsNone(row["unavailable_since"])
            self.assertFalse(events["queue"])
            self.assertEqual(row["classification"], "temporary")
        row, events = lh.apply_check(row, day(2), "temporary", code=404, status="HTTP 404", note="HTTP 404")
        self.assertEqual(row["fail_streak"], 3)
        self.assertEqual(row["unavailable_since"], day(2).isoformat())
        self.assertEqual(row["email_queued_on"], day(2).isoformat())
        self.assertEqual(row["first_failed"], day(0).isoformat())
        self.assertTrue(events["queue"])
        self.assertIsNone(row["hidden_since"])

    def test_same_day_rerun_does_not_add_a_streak_day(self):
        row, _events = lh.apply_check({}, D0, "temporary", code=503, status="HTTP 503", note="HTTP 503")
        row, events = lh.apply_check(row, D0, "temporary", code=503, status="HTTP 503", note="HTTP 503")
        self.assertEqual(row["fail_streak"], 1)
        self.assertFalse(events["queue"])
        self.assertIsNone(row["unavailable_since"])

    def test_a_gap_resets_the_streak(self):
        row, _events = lh.apply_check({}, D0, "temporary", code=0, status="no response", note="no response")
        row, events = lh.apply_check(row, day(3), "temporary", code=0, status="no response", note="no response")
        self.assertEqual(row["fail_streak"], 1)
        self.assertEqual(row["first_failed"], day(3).isoformat())
        self.assertFalse(events["queue"])

    def test_dead_is_unavailable_on_the_first_day(self):
        row, events = lh.apply_check({}, D0, "dead", code=410, status="HTTP 410", note="HTTP 410")
        self.assertEqual(row["fail_streak"], 1)
        self.assertEqual(row["unavailable_since"], D0.isoformat())
        self.assertEqual(row["email_queued_on"], D0.isoformat())
        self.assertTrue(events["queue"])
        self.assertTrue(lh.is_unavailable_row(row))
        self.assertFalse(lh.is_hidden_row(row))

    def test_recovery_clears_streak_unavailable_and_hidden(self):
        row, _events = lh.apply_check({}, D0, "dead", code=410, status="HTTP 410", note="HTTP 410")
        row, _events = lh.apply_check(row, day(14), "dead", code=410, status="HTTP 410", note="HTTP 410")
        self.assertEqual(row["hidden_since"], day(14).isoformat())
        row, events = lh.apply_check(row, day(15), "ok", code=200, status="ok", note=None)
        self.assertTrue(events["recovered"])
        self.assertEqual(row["classification"], "ok")
        self.assertEqual(row["fail_streak"], 0)
        self.assertIsNone(row["unavailable_since"])
        self.assertIsNone(row["hidden_since"])
        self.assertIsNone(row["email_queued_on"])
        self.assertIsNone(row["first_failed"])
        self.assertEqual(row["last_ok"], day(15).isoformat())
        self.assertFalse(lh.is_unavailable_row(row))
        self.assertFalse(lh.is_hidden_row(row))
        row, events = lh.apply_check(row, day(16), "temporary", code=404, status="HTTP 404", note="HTTP 404")
        self.assertEqual(row["fail_streak"], 1)
        self.assertFalse(events["queue"])

    def test_hide_starts_14_days_after_the_queue_date(self):
        row, _events = lh.apply_check({}, D0, "dead", code=0, status="DNS lookup failed (NXDOMAIN)", note="DNS lookup failed (NXDOMAIN)")
        row, events = lh.apply_check(row, day(13), "dead", code=0, status="DNS lookup failed (NXDOMAIN)", note="DNS lookup failed (NXDOMAIN)")
        self.assertIsNone(row["hidden_since"])
        self.assertFalse(events["hidden"])
        row, events = lh.apply_check(row, day(14), "dead", code=0, status="DNS lookup failed (NXDOMAIN)", note="DNS lookup failed (NXDOMAIN)")
        self.assertEqual(row["hidden_since"], day(14).isoformat())
        self.assertTrue(events["hidden"])
        self.assertTrue(lh.is_hidden_row(row))
        self.assertFalse(events["queue"])

    def test_resolved_on_blocks_the_hide_and_a_second_email(self):
        row, _events = lh.apply_check({}, D0, "dead", code=410, status="HTTP 410", note="HTTP 410")
        row["resolved_on"] = day(1).isoformat()
        row, events = lh.apply_check(row, day(14), "dead", code=410, status="HTTP 410", note="HTTP 410")
        self.assertIsNone(row["hidden_since"])
        self.assertFalse(events["queue"])
        self.assertFalse(lh.is_hidden_row(row))
        self.assertFalse(lh.is_unavailable_row(row))


class ClassifyTests(unittest.TestCase):
    def test_dead_signals_are_immediate_and_temporary_signals_are_not(self):
        self.assertEqual(lh.classify(410)[0], "dead")
        self.assertEqual(lh.classify(0, dns="nxdomain")[0], "dead")
        self.assertEqual(lh.classify(200, parked=True)[0], "dead")
        self.assertEqual(lh.classify(404, github_code=404)[0], "dead")
        self.assertEqual(lh.classify(404, github_only=True)[0], "dead")
        self.assertEqual(lh.classify(500, github_archived=True)[0], "dead")
        self.assertEqual(lh.classify(200, github_code=404)[0], "ok")
        self.assertEqual(lh.classify(200, github_archived=True)[0], "ok")
        self.assertEqual(lh.classify(404)[0], "temporary")
        self.assertEqual(lh.classify(503)[0], "temporary")
        self.assertEqual(lh.classify(0, dns="error")[0], "temporary")
        self.assertEqual(lh.classify(406)[0], "temporary")
        self.assertEqual(lh.classify(403, tls=True), ("temporary", "TLS error"))
        self.assertEqual(lh.classify(403)[0], "ok")
        self.assertEqual(lh.classify(429)[0], "ok")
        self.assertEqual(lh.classify(200)[0], "ok")

    def test_parking_phrases_and_a_live_page(self):
        self.assertTrue(chk.looks_parked("https://sold.example/", "This domain is for sale at a great price."))
        self.assertTrue(chk.looks_parked("https://sold.example/", "Buy this domain today."))
        self.assertTrue(chk.looks_parked("https://www.hugedomains.com/x", "welcome"))
        self.assertTrue(chk.looks_parked("https://dan.com/listing", "welcome"))
        self.assertTrue(chk.looks_parked("https://www.dan.com/", "welcome"))
        self.assertTrue(chk.looks_parked("https://park.example/", "GoDaddy parking courtesy page. This domain is parked."))
        self.assertFalse(chk.looks_parked("https://notdan.com/", "This name is for sale in a blog post about dan.com."))
        self.assertFalse(chk.looks_parked("https://app.example/", "Ship agents. Read the docs. Pricing is on the site."))
        self.assertTrue(chk.is_down(chk.link_row(200, note="parked")))
        self.assertFalse(chk.is_down(chk.link_row(200)))

    def test_inspect_marks_410_and_a_for_sale_page(self):
        self._public = chk.public
        chk.public = lambda u, resolve=None: True
        try:
            op = _Opener({("bot", "HEAD", "https://gone.example/"): 410})
            found = chk.inspect_link("https://gone.example/", op)
            self.assertEqual(found["code"], 410)
            self.assertEqual(lh.classify(found["code"], dns=found["dns"], parked=found["parked"])[0], "dead")
            body = b"<html><title>Buy this domain</title></html>"
            op = _Opener({
                ("bot", "HEAD", "https://park.example/"): (200, b""),
                ("bot", "GET", "https://park.example/"): (200, body),
            })
            found = chk.inspect_link("https://park.example/", op)
            self.assertEqual(found["code"], 200)
            self.assertTrue(found["parked"])
            self.assertEqual(lh.classify(found["code"], parked=found["parked"])[0], "dead")
        finally:
            chk.public = self._public


class SliceTests(unittest.TestCase):
    def test_slice_is_about_one_seventh_plus_new_and_failing(self):
        stable = [{"slug": f"tool-{i}", "added": "2020-01-01", "url": "https://example.com/t", "category": "coding"} for i in range(700)]
        fresh = [{"slug": f"new-{i}", "added": "2026-11-20", "url": "https://example.com/n", "category": "coding"} for i in range(11)]
        failing = [{"slug": f"down-{i}", "added": "2020-01-01", "url": "https://example.com/d", "category": "coding"} for i in range(5)]
        tools = stable + fresh + failing
        health = {"tools": {tool["slug"]: {"classification": "temporary", "fail_streak": 1, "last_checked": "2026-11-30"} for tool in failing}}
        today = dt.date(2026, 12, 9)
        seen = {tool["slug"]: set() for tool in stable}
        for offset in range(7):
            when = today + dt.timedelta(days=offset)
            chosen = {tool["slug"]: tier for tool, tier in lh.select(tools, health, when)}
            tiers = list(chosen.values())
            self.assertEqual(tiers.count("failing"), len(failing))
            self.assertEqual(tiers.count("new"), len(fresh))
            weekly = [slug for slug, tier in chosen.items() if tier == "weekly"]
            self.assertLess(len(weekly), len(stable))
            low = int(len(stable) / 7 * 0.6)
            high = int(len(stable) / 7 * 1.4) + 1
            self.assertGreaterEqual(len(weekly), low)
            self.assertLessEqual(len(weekly), high)
            self.assertEqual(len(chosen), len(weekly) + len(fresh) + len(failing))
            for slug in weekly:
                seen[slug].add(when.weekday())
            for tool in fresh:
                self.assertEqual(chosen[tool["slug"]], "new")
            for tool in failing:
                self.assertEqual(chosen[tool["slug"]], "failing")
        self.assertTrue(all(len(days) == 1 for days in seen.values()))
        self.assertEqual(sum(len(days) for days in seen.values()), len(stable))

    def test_current_catalog_plan_is_a_slice_not_the_whole_file(self):
        import json
        tools = json.loads((ROOT / "tools.json").read_text(encoding="utf-8"))
        health = {"version": 1, "tools": {}, "last_run": {}}
        today = dt.date(2026, 12, 9)
        linked = 0
        chosen_n = 0
        for kind in ("directory", "mcp"):
            pop = lh.population(tools, kind)
            chosen = lh.select(pop, health, today, "tiered")
            linked += sum(1 for tool in pop if lh.links_of(tool))
            chosen_n += len(chosen)
            tiers = {tier for _tool, tier in chosen}
            self.assertTrue(tiers <= {"new", "failing", "weekly"})
            self.assertNotIn("failing", tiers)
        self.assertGreater(linked, 1000)
        self.assertLess(chosen_n, linked)
        self.assertGreater(chosen_n, linked / 10)


class QueueAndDashboardTests(unittest.TestCase):
    def test_queue_entry_uses_a_maker_email_field_when_one_exists(self):
        tool = {"slug": "acme", "name": "Acme", "maker_email": "hi@acme.example"}
        row = {"first_failed": "2026-12-01", "email_queued_on": "2026-12-01", "classification": "dead"}
        entry = lh.queue_entry(tool, row, "HTTP 410")
        self.assertEqual(entry["email"], "hi@acme.example")
        self.assertEqual(entry["reason"], "HTTP 410")
        queue = []
        self.assertTrue(lh.append_unique(queue, entry))
        self.assertFalse(lh.append_unique(queue, dict(entry)))
        self.assertIsNone(lh.maker_email({"slug": "x", "email": "not an email"}))

    def test_dashboard_lists_unavailable_tools_and_zero_state(self):
        empty = lh.dashboard_html(lh.dashboard_summary({"tools": {}, "last_run": {}}, queue=[], today=D0))
        self.assertIn("Link health", empty)
        self.assertIn("Checked today by tier: new 0, failing 0, weekly 0.", empty)
        self.assertIn("No tools are currently unavailable.", empty)
        health = {"tools": {"acme": {
            "classification": "dead",
            "fail_streak": 1,
            "unavailable_since": "2026-12-01",
            "last_status": "HTTP 410",
            "hidden_since": None,
        }}, "last_run": {"date": "2026-12-01", "directory": {"date": "2026-12-01", "new": 2, "failing": 1, "weekly": 4}}}
        summary = lh.dashboard_summary(health, queue=[{"slug": "acme"}], today=D0)
        self.assertEqual(summary["checked_today"], {"new": 2, "failing": 1, "weekly": 4})
        self.assertEqual(summary["unavailable"], 1)
        self.assertEqual(summary["email_queue"], 1)
        html = lh.dashboard_html(summary)
        self.assertIn("acme", html)
        self.assertIn("HTTP 410", html)
        self.assertIn(">1<", html)


if __name__ == "__main__":
    unittest.main()
