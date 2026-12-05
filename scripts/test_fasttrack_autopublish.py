#!/usr/bin/env python3
"""Tests for scripts/fasttrack_autopublish.py (TASK-25 draft).

No network, no real catalog, no live Stripe. The validator and the repo
helpers are injected fakes; the only real code under test is the engine.
default_validate is tested with a stub add_tools module injected into
sys.modules (row construction + assert conversion) and with add_tools
absent (validator-unavailable hold). Run from the repo root:

  python3 scripts/test_fasttrack_autopublish.py
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fasttrack_autopublish as fta

NOW = 1796500000
CATALOG = [
    {"id": 1, "slug": "existing-tool", "name": "Existing Tool",
     "url": "https://existing.example.com", "website": "https://existing.example.com",
     "category": "research", "pricing": "Freemium", "audience": "builders",
     "description": "An existing listing."},
]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)", "", (s or "").lower()))


def dom(u):
    if not u:
        return ""
    return urlparse(u if "//" in u else "https://" + u).netloc.lower().removeprefix("www.")


class FakeValidator:
    """Returns a canned entry + logo sentinel; counts calls."""

    def __init__(self, err=None):
        self.calls = 0
        self.err = err

    def __call__(self, record):
        self.calls += 1
        if self.err:
            return {"ok": False, "reasons": [self.err]}
        entry = {
            "name": record["name"],
            "url": record["website"],
            "website": record["website"],
            "description": record["description"],
            "category": record["category"],
            "pricing": record["pricing"],
            "audience": record["audience"],
            "maturity": "Active",
            "verified": "2026-12-05",
            "added": "2026-12-05",
            "source": "manual",
        }
        if record.get("repo"):
            entry["repo"] = record["repo"]
            entry["github"] = f"https://github.com/{record['repo']}"
        return {"ok": True, "reasons": [], "entry": entry, "logo": ("FAKE-IMAGE", record["website"])}


class FakeHelpers:
    """Stand-ins for the repo helpers publish_record reuses."""

    def __init__(self):
        self.saved_logos = []

    def keys(self, tools):
        k = {"name": set(), "domain": set(), "repo": set()}
        for x in tools:
            k["name"].add(norm(x.get("name")))
            for u in (x.get("url"), x.get("website")):
                d = dom(u)
                if d:
                    k["domain"].add(d)
            repo = (x.get("repo") or x.get("github") or "")
            if repo:
                k["repo"].add(repo.lower().replace("https://github.com/", "").strip("/"))
        return k

    def blocked(self, name="", url="", website="", slug="", repo=""):
        return "blocked" in (name or "").lower()

    def save_logo(self, im, path):
        self.saved_logos.append(path)

    def stamp_new(self, entry):
        entry["maker_submitted"] = True
        entry.setdefault("submitted", "2026-12-05")
        return entry

    def stamp_copy_source(self, entry, source):
        return entry

    def blocks_for_new_listing(self, entry):
        if "thin" in (entry.get("name") or "").lower():
            return ["the description is too short for a new listing"]
        return []

    def as_dict(self):
        return {
            "keys": self.keys,
            "blocked": self.blocked,
            "save_logo": self.save_logo,
            "stamp_new": self.stamp_new,
            "stamp_copy_source": self.stamp_copy_source,
            "blocks_for_new_listing": self.blocks_for_new_listing,
        }


def record(**over):
    r = {
        "key": "sub:test123",
        "name": "Shiny New Tool",
        "website": "https://shiny.example.com",
        "category": "research",
        "pricing": "Freemium",
        "audience": "builders",
        "description": "A shiny new AI agent that researches the web and writes summaries.",
        "repo": "",
        "icon_url": "",
        "paid": True,
        "paid_at": NOW - 3600,
        "publish_after": NOW - 3600,
        "hold": False,
        "stripe_event": "evt_test",
        "amount_cents": 1500,
    }
    r.update(over)
    return r


def catalog():
    return [dict(x) for x in CATALOG]


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _publish(self, rec, cat=None, validate=None, helpers=None, **kw):
        cat = catalog() if cat is None else cat
        validate = validate or FakeValidator()
        helpers = helpers or FakeHelpers().as_dict()
        return fta.publish_record(rec, cat, root=self.root, now=NOW,
                                  validate=validate, helpers=helpers, **kw), cat, validate

    def test_valid_paid_publishes(self):
        rec = record()
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "publish")
        self.assertEqual(len(cat), 2)
        self.assertEqual(cat[1]["slug"], "shiny-new-tool")
        self.assertEqual(cat[1]["id"], 2)
        self.assertEqual(cat[1]["logo"], "assets/logos/shiny-new-tool.png")
        self.assertTrue(cat[1]["maker_submitted"])
        self.assertTrue(cat[1]["fast_track"])
        self.assertEqual(rec["published_at"], NOW)
        self.assertEqual(rec["published_slug"], "shiny-new-tool")
        self.assertIsNotNone(notice)
        self.assertEqual(notice["tool"], "Shiny New Tool")
        self.assertEqual(notice["live_url"], "https://agentscouthq.com/tools/shiny-new-tool.html")
        self.assertEqual(notice["paid_at"], NOW - 3600)
        self.assertEqual(notice["live_at"], NOW)
        self.assertEqual(notice["submission_key"], "sub:test123")
        self.assertIn("Shiny New Tool", notice["email"]["subject"])

    def test_invalid_missing_field_holds(self):
        rec = record(description="")
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "hold")
        self.assertIn("missing required field: description", reason)
        self.assertEqual(len(cat), 1)
        self.assertEqual(val.calls, 0)
        self.assertIsNone(notice)

    def test_validation_failure_holds(self):
        rec = record()
        (action, reason, notice), cat, val = self._publish(rec, validate=FakeValidator(err="no live link"))
        self.assertEqual(action, "hold")
        self.assertIn("no live link", reason)
        self.assertEqual(len(cat), 1)
        self.assertIsNone(notice)

    def test_global_hold_pauses_without_validating(self):
        rec = record()
        (action, reason, notice), cat, val = self._publish(rec, hold_global=True)
        self.assertEqual(action, "hold")
        self.assertIn("hold", reason.lower())
        self.assertEqual(val.calls, 0)
        self.assertEqual(len(cat), 1)

    def test_per_listing_hold_pauses(self):
        rec = record(hold=True)
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "hold")
        self.assertIn("per-listing hold", reason)
        self.assertEqual(val.calls, 0)

    def test_already_published_skips(self):
        rec = record(published_at=NOW - 100, published_slug="shiny-new-tool")
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "skip")
        self.assertEqual(len(cat), 1)
        self.assertEqual(val.calls, 0)

    def test_rerun_is_idempotent(self):
        rec = record()
        cat = catalog()
        helpers = FakeHelpers().as_dict()
        val = FakeValidator()
        action, _, _ = fta.publish_record(rec, cat, root=self.root, now=NOW, validate=val, helpers=helpers)
        self.assertEqual(action, "publish")
        self.assertEqual(len(cat), 2)
        action2, _, notice2 = fta.publish_record(rec, cat, root=self.root, now=NOW, validate=val, helpers=helpers)
        self.assertEqual(action2, "skip")
        self.assertEqual(len(cat), 2)
        self.assertIsNone(notice2)
        # A second, identical record for the same tool is also caught by the catalog.
        rec2 = record(key="sub:other")
        action3, reason3, _ = fta.publish_record(rec2, cat, root=self.root, now=NOW, validate=val, helpers=helpers)
        self.assertEqual(action3, "skip")
        self.assertIn("already in the catalog", reason3)

    def test_duplicate_domain_holds(self):
        # Same website as the existing listing but a different name: the
        # slug is new, so the dedupe check (not the slug check) catches it.
        rec = record(name="Existing Tool Clone", website="https://existing.example.com")
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "hold")
        self.assertIn("duplicate", reason)

    def test_blocklisted_holds(self):
        rec = record(name="Blocked Tool Deluxe")
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "hold")
        self.assertIn("blocklist", reason)

    def test_quality_gate_block_holds(self):
        rec = record(name="Thin Tool")
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "hold")
        self.assertIn("quality gate", reason)

    def test_not_paid_skips(self):
        rec = record(paid=False)
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "skip")
        self.assertEqual(val.calls, 0)

    def test_future_publish_after_skips(self):
        rec = record(publish_after=NOW + 3600)
        (action, reason, notice), cat, val = self._publish(rec)
        self.assertEqual(action, "skip")
        self.assertEqual(val.calls, 0)

    def test_missing_config_is_paused_safe(self):
        cfg = fta.load_config(self.root / "no-such-config.json")
        self.assertTrue(fta.config_hold(cfg))
        cfg2 = fta.load_config(self.root / "also-missing.json")
        self.assertTrue(cfg2["hold"])
        # ... and a sweep with no config file holds everything without validating.
        rec = record()
        cat = catalog()
        val = FakeValidator()
        report = fta.run_morning_sweep(
            cat, root=self.root,
            records_path=self.root / "paid.json",
            config_path=self.root / "no-such-config.json",
            notices_path=self.root / "notices.json", now=NOW,
            validate=val, helpers=FakeHelpers().as_dict())
        (self.root / "paid.json").write_text(json.dumps([rec]))
        report = fta.run_morning_sweep(
            cat, root=self.root,
            records_path=self.root / "paid.json",
            config_path=self.root / "no-such-config.json",
            notices_path=self.root / "notices.json", now=NOW,
            validate=val, helpers=FakeHelpers().as_dict())
        self.assertEqual(val.calls, 0)
        self.assertEqual(len(cat), 1)
        self.assertTrue(report["hold"])
        self.assertEqual(len(report["held"]), 2)  # global-hold line + the record

    def test_missing_records_file_is_noop(self):
        cat = catalog()
        report = fta.run_morning_sweep(
            cat, root=self.root,
            records_path=self.root / "no-paid.json",
            config_path=self.root / "no-config.json",
            notices_path=self.root / "notices.json", now=NOW,
            validate=FakeValidator(), helpers=FakeHelpers().as_dict())
        self.assertEqual(report["published"], [])
        self.assertEqual(report["held"], [])
        self.assertEqual(report["skipped"], [])
        self.assertFalse((self.root / "notices.json").exists())

    def test_sweep_writes_records_and_notices(self):
        recs = [record(), record(key="sub:held", hold=True), record(key="sub:free", paid=False)]
        (self.root / "paid.json").write_text(json.dumps(recs))
        (self.root / "config.json").write_text(json.dumps({"hold": False}))
        cat = catalog()
        report = fta.run_morning_sweep(
            cat, root=self.root,
            records_path=self.root / "paid.json",
            config_path=self.root / "config.json",
            notices_path=self.root / "notices.json", now=NOW,
            validate=FakeValidator(), helpers=FakeHelpers().as_dict())
        self.assertEqual(len(report["published"]), 1)
        self.assertEqual(len(report["held"]), 1)
        self.assertEqual(len(report["skipped"]), 1)
        self.assertEqual(len(cat), 2)
        saved = json.loads((self.root / "paid.json").read_text())
        self.assertEqual(saved[0]["published_slug"], "shiny-new-tool")
        notices = json.loads((self.root / "notices.json").read_text())
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0]["kind"], "fasttrack-live")
        # Second run: the published one skips, no duplicate notice.
        report2 = fta.run_morning_sweep(
            cat, root=self.root,
            records_path=self.root / "paid.json",
            config_path=self.root / "config.json",
            notices_path=self.root / "notices.json", now=NOW,
            validate=FakeValidator(), helpers=FakeHelpers().as_dict())
        self.assertEqual(report2["published"], [])
        self.assertEqual(len(json.loads((self.root / "notices.json").read_text())), 1)
        self.assertEqual(len(cat), 2)

    def test_dry_run_writes_nothing(self):
        recs = [record()]
        (self.root / "paid.json").write_text(json.dumps(recs))
        (self.root / "config.json").write_text(json.dumps({"hold": False}))
        cat = catalog()
        before = (self.root / "paid.json").read_text()
        report = fta.run_morning_sweep(
            cat, root=self.root,
            records_path=self.root / "paid.json",
            config_path=self.root / "config.json",
            notices_path=self.root / "notices.json", now=NOW,
            validate=FakeValidator(), helpers=FakeHelpers().as_dict(),
            dry_run=True)
        self.assertEqual(len(report["published"]), 1)
        self.assertEqual((self.root / "paid.json").read_text(), before)
        self.assertFalse((self.root / "notices.json").exists())
        self.assertEqual(len(cat), 2)  # in-memory only; nothing persisted


class DefaultValidateTest(unittest.TestCase):
    """default_validate with a stub add_tools (no network)."""

    def _stub_add_tools(self, verify):
        import types

        stub = types.ModuleType("add_tools")
        stub.CATS = {"research", "coding"}
        stub.PRICES = {"Freemium", "Paid"}
        stub.verify = verify
        sys.modules["add_tools"] = stub
        return stub

    def tearDown(self):
        sys.modules.pop("add_tools", None)

    def test_missing_add_tools_holds(self):
        sys.modules.pop("add_tools", None)
        result = fta.default_validate(record())
        self.assertFalse(result["ok"])
        self.assertIn("not available", result["reasons"][0])

    def test_bad_category_holds_without_network(self):
        def verify(row):
            raise AssertionError(("research", "Bogus"))

        self._stub_add_tools(verify)
        result = fta.default_validate(record(category="Bogus"))
        self.assertFalse(result["ok"])
        self.assertIn("unknown category", result["reasons"][0])

    def test_missing_field_holds_before_verify(self):
        called = []

        def verify(row):
            called.append(row)
            return {"err": None, "e": {}, "logo": ("img", "url")}

        self._stub_add_tools(verify)
        result = fta.default_validate(record(description=""))
        self.assertFalse(result["ok"])
        self.assertIn("missing required field", result["reasons"][0])
        self.assertEqual(called, [])

    def test_verify_row_shape_and_success(self):
        seen = {}

        def verify(row):
            seen["row"] = row
            return {"err": None, "e": {"name": "Shiny New Tool"}, "logo": ("img", "url")}

        self._stub_add_tools(verify)
        result = fta.default_validate(record(repo="acme/shiny"))
        self.assertTrue(result["ok"])
        self.assertEqual(result["entry"], {"name": "Shiny New Tool"})
        self.assertEqual(
            seen["row"],
            ["acme/shiny", "research", "Freemium", "builders",
             "A shiny new AI agent that researches the web and writes summaries.",
             "Shiny New Tool", "https://shiny.example.com", ""],
        )

    def test_verify_error_becomes_hold_reason(self):
        def verify(row):
            return {"err": "no logo", "name": "Shiny New Tool"}

        self._stub_add_tools(verify)
        result = fta.default_validate(record())
        self.assertFalse(result["ok"])
        self.assertEqual(result["reasons"], ["no logo"])


if __name__ == "__main__":
    unittest.main()
