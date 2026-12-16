"""Tests for the Fast-Track audit fold-in (TASK-25 draft).

Covers the fast_track_precheck()
in scripts/guards/listing_quality_gate.py, scripts/fast_track_publish.py
(the per-payment publish path). No network, no repo, no Stripe: every
repo checker is injected as a stub, and the feature_tool step is a fake
runner. Run from the repo root or the scripts dir:

  python3 scripts/test_fast_track_publish.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
GUARDS = SCRIPTS / "guards"
if str(GUARDS) not in sys.path:
    sys.path.insert(0, str(GUARDS))

import fast_track_publish as ftp
import listing_quality_gate as lqg

RULES = lqg.load_rules()
NOW = 1_764_900_000

STUB_CHECKERS = {
    "logo_problem": lambda tool: None,
    "check_link": lambda url: None,
    "takedown_blocked": lambda **kw: False,
    "decision_problem": lambda tool, rich: None,
}

GOOD_DESC = (
    "Widget Thing turns a rough product idea into a working checklist in one pass. "
    "It drafts the launch tasks, assigns an owner to each step, and tracks the work "
    "in a single shared view. Makers paste their notes and get a plan they can hand "
    "to a teammate without rewriting anything first."
)
GOOD_RICH = {
    "description": GOOD_DESC,
    "features": [
        "Turns rough notes into an ordered launch checklist with owners.",
        "Tracks every launch task in one shared view for the whole team.",
        "Exports the finished plan as a printable page for standups.",
        "Sends a daily digest of overdue launch tasks to the whole team by email.",
    ],
    "who": "Built for indie hackers and small teams shipping their first launch together.",
    "long": "The checklist stays editable after export, so a plan can change mid-launch.",
    "pricing": "Free",
}


def good_tool(**overrides):
    tool = {
        "slug": "widget-thing",
        "name": "Widget Thing",
        "website": "https://widget.example.com",
        "url": "https://widget.example.com",
        "description": GOOD_DESC,
        "category": "AI agents",
        "pricing": "Free",
        "pricing_checked": "2026-12-05",
        "repo": "",
        "github": "",
        "audience_detail": "Indie hackers and small teams shipping their first launch together.",
        "fast_track": True,
    }
    tool.update(overrides)
    return tool


def good_record(**overrides):
    record = {
        "key": "sub:abc123",
        "name": "Widget Thing",
        "website": "https://widget.example.com",
        "category": "AI agents",
        "pricing": "Free",
        "audience": "Indie hackers and small teams shipping their first launch together.",
        "description": GOOD_DESC,
        "features": GOOD_RICH["features"],
        "repo": "",
        "icon_url": "",
        "paid": True,
        "paid_at": NOW - 3600,
        "publish_after": NOW - 60,
        "payment_id": "cs_test_123",
        "amount_cents": 1500,
        "livemode": True,
        "pricing_checked": "2026-12-05",
        "published_at": None,
        "published_slug": None,
    }
    record.update(overrides)
    return record


class FakeFeatureTool:
    """Stand-in for scripts/feature_tool.py add --reason=paid --expires=+7d."""

    def __init__(self):
        self.calls: list[tuple] = []
        self.exit_code = 0

    def __call__(self, path, slug):
        self.calls.append((str(path), slug))
        return self.exit_code


class TestPrecheck(unittest.TestCase):
    def test_good_tool_passes(self):
        self.assertEqual(
            lqg.fast_track_precheck(good_tool(), GOOD_RICH, RULES,
                                    payment={"amount_cents": 1500, "livemode": True,
                                             "payment_id": "cs_test_123"},
                                    **STUB_CHECKERS),
            [],
        )

    def test_short_description_fails(self):
        problems = lqg.fast_track_precheck(
            good_tool(description="Too short."), GOOD_RICH, RULES, **STUB_CHECKERS)
        self.assertTrue(any("description is" in p for p in problems))

    def test_thin_enrichment_fails(self):
        problems = lqg.fast_track_precheck(
            good_tool(), {"description": GOOD_DESC}, RULES, **STUB_CHECKERS)
        self.assertTrue(problems, "a bare rich record must fail the enrichment bar")

    def test_payment_checks(self):
        base = {"amount_cents": 1500, "livemode": True, "payment_id": "cs_test_123"}
        bad_amount = lqg.fast_track_precheck(
            good_tool(), GOOD_RICH, RULES,
            payment={**base, "amount_cents": 1000}, **STUB_CHECKERS)
        self.assertTrue(any("not $15" in p for p in bad_amount))
        test_mode = lqg.fast_track_precheck(
            good_tool(), GOOD_RICH, RULES,
            payment={**base, "livemode": False}, **STUB_CHECKERS)
        self.assertTrue(any("livemode" in p for p in test_mode))
        no_id = lqg.fast_track_precheck(
            good_tool(), GOOD_RICH, RULES,
            payment={**base, "payment_id": ""}, **STUB_CHECKERS)
        self.assertTrue(any("payment id is missing" in p for p in no_id))

    def test_injected_checkers_are_used(self):
        logo = lqg.fast_track_precheck(
            good_tool(), GOOD_RICH, RULES,
            logo_problem=lambda tool: "logo is missing", **{k: v for k, v in STUB_CHECKERS.items() if k != "logo_problem"})
        self.assertIn("logo is missing", logo)
        blocked = lqg.fast_track_precheck(
            good_tool(), GOOD_RICH, RULES,
            takedown_blocked=lambda **kw: True, **{k: v for k, v in STUB_CHECKERS.items() if k != "takedown_blocked"})
        self.assertIn("takedown blocklist", blocked)
        link = lqg.fast_track_precheck(
            good_tool(), GOOD_RICH, RULES,
            check_link=lambda url: "link is dead", **{k: v for k, v in STUB_CHECKERS.items() if k != "check_link"})
        self.assertIn("link is dead", link)

    def test_not_a_listing_row(self):
        self.assertEqual(
            lqg.fast_track_precheck({"name": "No slug"}, {}, RULES, **STUB_CHECKERS),
            ["not a listing row (missing slug or description)"],
        )


class TestPublish(unittest.TestCase):
    def setUp(self):
        self.runner = FakeFeatureTool()

    def _publish(self, record, tools=None, rich=None, **kw):
        tools = [] if tools is None else tools
        rich = {} if rich is None else rich
        report = ftp.publish_paid(
            [record], tools, rich, now=NOW,
            checkers=dict(STUB_CHECKERS), run_feature_tool=self.runner,
            rules=RULES, **kw)
        return report, tools, rich

    def test_happy_path_publishes(self):
        record = good_record()
        report, tools, rich = self._publish(record)
        self.assertEqual(report["held"], [])
        self.assertEqual(len(tools), 1)
        self.assertTrue(tools[0]["fast_track"])
        self.assertEqual(tools[0]["payment_id"], "cs_test_123")
        self.assertEqual(tools[0]["slug"], "widget-thing")
        self.assertIn("widget-thing", rich)
        self.assertEqual(record["published_slug"], "widget-thing")
        self.assertEqual(record["published_at"], NOW)
        self.assertEqual(len(self.runner.calls), 1)
        self.assertEqual(self.runner.calls[0][1], "widget-thing")
        self.assertTrue(any("Fast-Track live" in s for s in report["summaries"]))

    def test_default_feature_tool_runner_passes_the_paid_flags(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            seen = root / "argv.json"
            script = root / "feature_tool.py"
            script.write_text(
                "import json, sys\n"
                f"open({str(seen)!r}, 'w').write(json.dumps(sys.argv[1:]))\n",
                encoding="utf-8",
            )
            code = ftp._default_feature_tool_runner(script, "widget-thing")
            self.assertEqual(code, 0)
            self.assertEqual(
                json.loads(seen.read_text(encoding="utf-8")),
                ["add", "--reason=paid", "--expires=+7d", "widget-thing"],
            )
            self.assertEqual(
                ftp._default_feature_tool_runner(root / "missing.py", "widget-thing"), 127)

    def test_duplicate_payment_id_writes_nothing(self):
        tools = [{"slug": "other-tool", "payment_id": "cs_test_123", "fast_track": True}]
        report, tools, rich = self._publish(good_record(), tools=tools)
        self.assertEqual(len(report["held"]), 1)
        self.assertEqual(len(tools), 1)
        self.assertEqual(self.runner.calls, [])

    def test_skips(self):
        for overrides in (
            {"paid": False},
            {"publish_after": NOW + 3600},
            {"published_at": NOW - 10, "published_slug": "widget-thing"},
        ):
            record = good_record(**overrides)
            report, tools, rich = self._publish(record)
            self.assertEqual(report["skipped"], [report["skipped"][0]])
            self.assertEqual(tools, [])
            self.assertEqual(self.runner.calls, [])

    def test_precheck_failure_writes_nothing(self):
        record = good_record(description="Too short.")
        report, tools, rich = self._publish(record)
        self.assertEqual(len(report["held"]), 1)
        self.assertIn("precheck failed", report["held"][0])
        self.assertEqual(tools, [])
        self.assertEqual(self.runner.calls, [])

    def test_missing_payment_id_writes_nothing(self):
        record = good_record(payment_id="")
        report, tools, rich = self._publish(record)
        self.assertEqual(len(report["held"]), 1)
        self.assertIn("payment id is missing", report["held"][0])
        self.assertEqual(self.runner.calls, [])

    def test_feature_tool_failure_writes_nothing(self):
        self.runner.exit_code = 3
        record = good_record()
        report, tools, rich = self._publish(record)
        self.assertEqual(len(report["held"]), 1)
        self.assertIn("feature_tool add failed", report["held"][0])
        self.assertEqual(tools, [])
        self.assertEqual(rich, {})

    def test_dry_run_writes_nothing(self):
        record = good_record()
        report, tools, rich = self._publish(record, dry_run=True)
        self.assertEqual(len(report["published"]), 1)
        self.assertEqual(tools, [])
        self.assertEqual(rich, {})
        self.assertEqual(self.runner.calls, [])
        self.assertIsNone(record["published_at"])

    def test_second_run_is_a_no_op(self):
        record = good_record()
        tools, rich = [], {}
        first = ftp.publish_paid([record], tools, rich, now=NOW,
                                 checkers=dict(STUB_CHECKERS),
                                 run_feature_tool=self.runner, rules=RULES)
        second = ftp.publish_paid([record], tools, rich, now=NOW,
                                  checkers=dict(STUB_CHECKERS),
                                  run_feature_tool=self.runner, rules=RULES)
        self.assertEqual(len(first["published"]), 1)
        self.assertEqual(len(second["published"]), 0)
        self.assertEqual(len(second["skipped"]), 1)
        self.assertEqual(len(tools), 1)
        self.assertEqual(len(self.runner.calls), 1)


class TestCli(unittest.TestCase):
    def test_cli_publishes_then_skips_on_rerun(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "scripts").mkdir()
            fake_tool = root / "scripts" / "feature_tool.py"
            fake_tool.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
            stub_dir = root / "stubs"
            stub_dir.mkdir()
            (stub_dir / "build_logocheck.py").write_text(
                "def problem(tool):\n    return None\n", encoding="utf-8")
            (stub_dir / "check_mcp_links.py").write_text(
                "def check_link(url):\n    return None\n", encoding="utf-8")
            (stub_dir / "takedown_blocklist.py").write_text(
                "def blocked(**kw):\n    return False\n", encoding="utf-8")
            (stub_dir / "decision_guard.py").write_text(
                "def problem(tool, rich):\n    return None\n", encoding="utf-8")
            sys.path.insert(0, str(stub_dir))
            try:
                records = root / "fasttrack-paid.json"
                records.write_text(json.dumps([good_record()]), encoding="utf-8")
                tools = root / "tools.json"
                tools.write_text("[]", encoding="utf-8")
                rich = root / "tool_rich.json"
                rich.write_text("{}", encoding="utf-8")
                code = ftp.main([str(records), "--tools", str(tools), "--rich", str(rich),
                                 "--feature-tool", str(fake_tool),
                                 "--now", str(NOW)])
                self.assertEqual(code, 0)
                written_tools = json.loads(tools.read_text(encoding="utf-8"))
                self.assertEqual(len(written_tools), 1)
                self.assertTrue(written_tools[0]["fast_track"])
                written_rich = json.loads(rich.read_text(encoding="utf-8"))
                self.assertIn("widget-thing", written_rich)
                code2 = ftp.main([str(records), "--tools", str(tools), "--rich", str(rich),
                                  "--feature-tool", str(fake_tool),
                                  "--now", str(NOW)])
                self.assertEqual(code2, 0)
                self.assertEqual(
                    len(json.loads(tools.read_text(encoding="utf-8"))), 1)
            finally:
                sys.path.remove(str(stub_dir))



if __name__ == "__main__":
    unittest.main()
