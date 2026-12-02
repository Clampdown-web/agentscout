#!/usr/bin/env python3
"""Tests for the listing quality gate.

Covers the copy_source hold (not maker_submitted), a hold that does not fail
the run, the length and one-sentence rules on new listings versus edits, and
a noindex-to-index flip.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "guards"))

import listing_quality_gate as gate  # noqa: E402

KAGI = "Official Kagi MCP server with search and page-extraction tools backed by the Kagi API."
ONE_LINER = (
    "Northwind Desk books clinic visits from the practice calendar and answers "
    "after-hours questions for the front desk without a separate call center or a second scheduling product."
)
GOOD = (
    "Northwind Desk is a scheduling desk for clinic front offices. "
    "It books visits from the clinic's own calendar and answers after-hours questions. "
    "The front desk gets a morning list of patients who still need a call. "
    "The maker publishes a monthly plan for one location."
)
LONGS = [
    "Staff can pause booking for one provider without turning the whole desk off.",
    "The audit log shows who changed a visit and the clinic manager can export it.",
    "A callback list names patients who asked for a call before noon.",
    "Reception can keep texts, visits, and callbacks on this one desk.",
]
RICH = {
    "long": LONGS,
    "who": "Clinic front offices that answer their own phones and book visits from one desk.",
    "features": ["Pause booking for one provider without turning the desk off"],
}


def page(description: str, noindex: bool) -> str:
    robots = '<meta name="robots" content="noindex,follow">\n' if noindex else ""
    return (
        "<!doctype html><html><head>\n"
        f"{robots}"
        f'<meta name="description" content="{description}">\n'
        "</head><body>\n"
        f'<p class="lede">{description}</p>\n'
        "</body></html>\n"
    )


class Repo:
    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name)
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")

    def git(self, *args: str) -> str:
        env = os.environ.copy()
        env.setdefault("GIT_AUTHOR_NAME", "Test")
        env.setdefault("GIT_AUTHOR_EMAIL", "test@example.com")
        env.setdefault("GIT_COMMITTER_NAME", "Test")
        env.setdefault("GIT_COMMITTER_EMAIL", "test@example.com")
        result = subprocess.run(
            ["git", "-C", str(self.path), *args],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
        return result.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def write_json(self, rel: str, data: object) -> None:
        self.write(rel, json.dumps(data) + "\n")

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-m", message)
        return self.git("rev-parse", "HEAD")

    def close(self) -> None:
        self._tmp.cleanup()


def _listing(**overrides: object) -> dict:
    row = {
        "slug": "example",
        "name": "Example",
        "description": GOOD,
        "source": "Reviewed submission",
        "pricing": "Paid",
        "pricing_detail": "Plans start at $49 a month for one location on the maker's pricing page. Checked 2026-11-28.",
    }
    row.update(overrides)
    return row


class RuleTextTests(unittest.TestCase):
    def test_thresholds_match_the_rules_file(self) -> None:
        self.assertEqual(len(KAGI), 86)
        self.assertEqual(len(gate.words(KAGI)), 15)
        self.assertGreaterEqual(len(ONE_LINER), 120)
        self.assertGreaterEqual(len(gate.words(ONE_LINER)), 20)
        loaded = json.loads((ROOT / "data" / "listing_rules.json").read_text(encoding="utf-8"))
        self.assertEqual(loaded["min_description_chars"], 120)
        self.assertEqual(loaded["min_description_words"], 20)
        self.assertEqual(loaded["min_unique_sentences_for_index"], 4)
        self.assertEqual(loaded["daily_free_indexable_cap"], 2)
        self.assertEqual(loaded["allowed_reviewers"], ["CEO Grok", "SEO bot"])
        self.assertEqual(loaded["review_sources"], ["directory", "research"])
        rules = gate.load_rules(ROOT)
        self.assertEqual(rules["min_description_chars"], 120)
        self.assertEqual(rules["min_description_words"], 20)

    def test_rules_document_states_the_owner_decisions(self) -> None:
        text = (ROOT / "docs" / "LISTING_RULES.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Listing rules\n\nEvery scheduled run, build, enrichment, and ingest job must read this file first."))
        self.assertIn("Every new listing must meet this minimum before it can publish.", text)
        self.assertIn("flagged for owner review", text)
        self.assertIn("at least 4 product-specific sentences", text)
        self.assertIn("No invented details.", text)
        for phrase in (
            "120 characters",
            "20 words",
            "copy_source",
            "maker_submitted",
            "Verdict Protocol",
            "ClaimGate",
            "CEO Grok",
            "SEO bot",
            "no owner-review step",
            "kagi-mcp",
            "86 characters",
            "Fast-Track",
            "enrich_fast_track_before_flip",
            "daily free indexable page cap is 2",
            "version strings are not required",
            "technical section",
            "Product names, client names, category names, and protocol names stay required",
        ):
            self.assertIn(phrase, text, phrase)
        self.assertIn("The hold does not look at `maker_submitted`.", text)
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("docs/LISTING_RULES.md", agents)
        self.assertIn("docs/LISTING_RULES.md", (ROOT / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertIn("LISTING_RULES.md", (ROOT / "docs" / "pipeline.md").read_text(encoding="utf-8"))
        self.assertIn("docs/LISTING_RULES.md", (ROOT / ".cursor" / "rules" / "listing-quality.mdc").read_text(encoding="utf-8"))


class HoldKeyTests(unittest.TestCase):
    def test_reviewed_submission_with_null_maker_flag_is_not_held(self) -> None:
        # Verdict Protocol and ClaimGate are maker listings. maker_submitted is null.
        # The hold must not key off that flag, or these rows would be stopped.
        verdict = _listing(
            slug="verdict-protocol",
            name="Verdict Protocol",
            source="Reviewed submission",
            maker_submitted=None,
        )
        claim = _listing(
            slug="claimgate",
            name="ClaimGate",
            source="Reviewed submission",
        )
        self.assertIsNone(claim.get("maker_submitted"))
        self.assertFalse(gate.is_held(verdict))
        self.assertFalse(gate.is_held(claim))
        directory_source_only = _listing(source="directory", maker_submitted=None)
        self.assertNotIn("copy_source", directory_source_only)
        self.assertFalse(gate.is_held(directory_source_only))

    def test_copy_source_holds_even_when_maker_submitted_is_true(self) -> None:
        rules = gate.load_rules(ROOT)
        held = _listing(copy_source="directory", maker_submitted=True, source="Reviewed submission")
        self.assertTrue(gate.is_held(held, rules))
        research = _listing(copy_source="Research", maker_submitted=None)
        self.assertTrue(gate.is_held(research, rules))
        cleared = _listing(
            copy_source="directory",
            maker_submitted=None,
            copy_reviewed={"date": "2026-11-28", "reviewer": "CEO Grok"},
        )
        self.assertFalse(gate.is_held(cleared, rules))
        bot = _listing(
            copy_source="research",
            copy_reviewed={"date": "2026-11-28", "reviewer": "SEO bot"},
        )
        self.assertFalse(gate.is_held(bot, rules))
        owner = _listing(
            copy_source="directory",
            copy_reviewed={"date": "2026-11-28", "reviewer": "Owner"},
        )
        self.assertTrue(gate.is_held(owner, rules), "there is no owner-review step")

    def test_importer_stamps_copy_source_without_using_maker_submitted(self) -> None:
        row = {"name": "Example", "maker_submitted": True}
        gate.stamp_copy_source(row, "directory")
        self.assertEqual(row["copy_source"], "directory")
        self.assertTrue(row["maker_submitted"])
        reviewed = {"name": "Verdict Protocol"}
        gate.stamp_copy_source(reviewed, "Reviewed submission")
        self.assertNotIn("copy_source", reviewed)
        sweep = {"name": "Example"}
        gate.stamp_copy_source(sweep, "Research (art, design, 3D & photo sweep)")
        self.assertNotIn("copy_source", sweep)
        source = (ROOT / "scripts" / "add_tools.py").read_text(encoding="utf-8")
        self.assertIn("stamp_copy_source(e, SOURCE)", source)
        self.assertLess(source.index("stamp_new(e)"), source.index("stamp_copy_source(e, SOURCE)"))


class GateBehaviorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()

    def tearDown(self) -> None:
        self.repo.close()

    def _evaluate(self, base: str) -> gate.Result:
        return gate.evaluate(self.repo.path, base, "HEAD")

    def test_hold_does_not_fail_the_run(self) -> None:
        # An existing copy_source row stays a hold note, and it does not fail the run.
        # A new upload that misses the minimum is blocked instead, in the test below.
        row = _listing(
            slug="promarkia",
            name="Promarkia",
            description=KAGI,
            copy_source="directory",
            maker_submitted=True,
            source="directory",
            pricing="See site",
            pricing_detail="",
        )
        self.repo.write_json("tools.json", [row])
        self.repo.write("tools/promarkia.html", page(KAGI, noindex=True))
        base = self.repo.commit("existing held row")
        self.repo.write("README.md", "no listing change\n")
        self.repo.commit("docs only")
        result = self._evaluate(base)
        self.assertEqual(result.blocks, [])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(len(result.holds), 1)
        self.assertIn("promarkia", result.holds[0].lower())
        self.assertIn("not kept out of the index", result.holds[0].lower())
        self.assertIn("does not fail", result.holds[0].lower())
        self.assertIn("promarkia", gate.held_slugs([row]))

    def test_already_indexable_directory_listing_stays_indexable(self) -> None:
        # A live page with copy_source directory is report-only. The hold step
        # does not include it, so the build does not write noindex.
        row = _listing(
            slug="live-desk",
            name="Live Desk",
            description=KAGI,
            copy_source="directory",
            source="directory",
            pricing="See site",
            pricing_detail="",
        )
        self.repo.write_json("tools.json", [row])
        self.repo.write("tools/live-desk.html", page(KAGI, noindex=False))
        base = self.repo.commit("live directory listing")
        self.repo.write("README.md", "no listing change\n")
        self.repo.commit("docs only")
        result = self._evaluate(base)
        self.assertEqual(result.blocks, [])
        self.assertEqual(result.exit_code, 0)
        self.assertFalse(any("live-desk" in item for item in result.holds), result.holds)
        self.assertTrue(
            any("live-desk" in item and "already indexable" in item and "not held" in item for item in result.reports),
            result.reports,
        )
        published = gate.indexable_slugs(self.repo.path, base)
        self.assertIn("live-desk", published)
        held = gate.held_slugs([row], published=published)
        self.assertNotIn("live-desk", held)
        html = (self.repo.path / "tools" / "live-desk.html").read_text(encoding="utf-8")
        self.assertNotIn("noindex", html)

    def test_build_hold_step_skips_pages_already_indexable(self) -> None:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import index_hold
        held = index_hold.prepare_before_index()
        live = gate.indexable_slugs(ROOT, "WORKTREE")
        self.assertTrue(held.isdisjoint(live), sorted(held & live)[:12])

    def test_too_short_new_upload_is_blocked_for_owner_review(self) -> None:
        row = _listing(
            slug="tiny-upload",
            name="Tiny Upload",
            description=KAGI,
            pricing="See site",
            pricing_detail="",
            fast_track=True,
        )
        messages = gate.blocks_for_new_listing(row)
        self.assertTrue(messages, messages)
        self.assertIn("under the minimum", messages[0])
        self.assertIn("held out of publishing", messages[0])
        self.assertIn("flagged for owner review", messages[0])
        ready = _listing(slug="northwind-desk", name="Northwind Desk", description=GOOD)
        self.assertEqual(gate.blocks_for_new_listing(ready, RICH), [])

    def test_new_short_description_blocks_and_an_existing_edit_does_not(self) -> None:
        existing = _listing(
            slug="kagi-mcp",
            name="Kagi MCP",
            description=GOOD,
            pricing="Open source",
        )
        self.repo.write_json("tools.json", [existing])
        self.repo.write_json("tool_rich.json", {"kagi-mcp": RICH})
        self.repo.write("tools/kagi-mcp.html", page(GOOD, noindex=False))
        base = self.repo.commit("existing kagi")
        # The cleanup rewrite is 86 characters. It must stay report-only.
        existing["description"] = KAGI
        newbie = _listing(
            slug="tiny-new",
            name="Tiny New",
            description=KAGI,
            pricing="See site",
            pricing_detail="",
        )
        self.repo.write_json("tools.json", [existing, newbie])
        self.repo.write("tools/kagi-mcp.html", page(KAGI, noindex=False))
        self.repo.write("tools/tiny-new.html", page(KAGI, noindex=True))
        self.repo.commit("edit kagi and add a short listing")
        result = self._evaluate(base)
        self.assertTrue(any("tiny-new" in item and "under the minimum" in item for item in result.blocks), result.blocks)
        self.assertFalse(any("kagi-mcp" in item for item in result.blocks), result.blocks)
        self.assertTrue(any("kagi-mcp" in item and "86 characters" in item and "not blocked" in item for item in result.reports), result.reports)
        self.assertEqual(result.exit_code, 1)

    def test_new_repeated_one_liner_blocks(self) -> None:
        row = _listing(
            slug="one-line",
            name="One Line",
            description=ONE_LINER,
            pricing="See site",
            pricing_detail="",
        )
        self.repo.write_json("tools.json", [])
        base = self.repo.commit("empty")
        self.repo.write_json("tools.json", [row])
        self.repo.write("tools/one-line.html", page(ONE_LINER, noindex=True))
        self.repo.commit("new one liner")
        result = self._evaluate(base)
        self.assertEqual(len(result.blocks), 1, result.blocks)
        self.assertIn("one sentence", result.blocks[0])
        self.assertNotIn("under the minimum", result.blocks[0])

    def test_existing_one_liner_edit_is_report_only(self) -> None:
        row = _listing(
            slug="one-line",
            name="One Line",
            description=GOOD,
            pricing="Paid",
        )
        self.repo.write_json("tools.json", [row])
        self.repo.write_json("tool_rich.json", {"one-line": RICH})
        self.repo.write("tools/one-line.html", page(GOOD, noindex=False))
        base = self.repo.commit("rich listing")
        row["description"] = ONE_LINER
        row["pricing"] = "See site"
        row["pricing_detail"] = ""
        self.repo.write_json("tools.json", [row])
        self.repo.write_json("tool_rich.json", {})
        self.repo.write("tools/one-line.html", page(ONE_LINER, noindex=False))
        self.repo.commit("rewrite down to one sentence")
        result = self._evaluate(base)
        self.assertEqual(result.blocks, [], result.blocks)
        self.assertTrue(any("one-line" in item and "not blocked" in item for item in result.reports), result.reports)

    def test_noindex_to_index_flip_with_template_copy_is_report_only(self) -> None:
        row = _listing(
            slug="thin-flip",
            name="Thin Flip",
            description=ONE_LINER,
            pricing="See site",
            pricing_detail="",
        )
        self.repo.write_json("tools.json", [row])
        self.repo.write("tools/thin-flip.html", page(ONE_LINER, noindex=True))
        base = self.repo.commit("noindex template")
        self.repo.write("tools/thin-flip.html", page(ONE_LINER, noindex=False))
        self.repo.commit("flip to indexable")
        result = self._evaluate(base)
        self.assertEqual(result.blocks, [], result.blocks)
        self.assertEqual(result.exit_code, 0)
        self.assertTrue(any("thin-flip" in item and "flips from noindex to indexable" in item for item in result.reports), result.reports)
        self.assertTrue(any("one sentence" in item for item in result.reports), result.reports)

    def test_good_enriched_listing_passes_including_a_flip(self) -> None:
        self.repo.write_json("tools.json", [])
        base = self.repo.commit("empty")
        row = _listing(
            slug="northwind-desk",
            name="Northwind Desk",
            description=GOOD,
            source="Reviewed submission",
            maker_submitted=None,
            pricing="Paid",
        )
        self.repo.write_json("tools.json", [row])
        self.repo.write_json("tool_rich.json", {"northwind-desk": RICH})
        self.repo.write("tools/northwind-desk.html", page(GOOD, noindex=False))
        self.repo.commit("enriched indexable listing")
        result = self._evaluate(base)
        self.assertEqual(result.blocks, [], result.blocks)
        self.assertEqual(result.holds, [], result.holds)
        self.assertEqual(result.exit_code, 0)
        self.assertFalse(gate.is_held(row))

    def test_fast_track_flip_runs_enrichment_first_and_does_not_block(self) -> None:
        paid = _listing(
            slug="paid-desk",
            name="Paid Desk",
            description=ONE_LINER,
            pricing="See site",
            pricing_detail="",
            fast_track=True,
        )
        free = _listing(
            slug="free-desk",
            name="Free Desk",
            description=ONE_LINER,
            pricing="See site",
            pricing_detail="",
        )
        self.repo.write_json("tools.json", [paid, free])
        self.repo.write("tools/paid-desk.html", page(ONE_LINER, noindex=True))
        self.repo.write("tools/free-desk.html", page(ONE_LINER, noindex=True))
        base = self.repo.commit("both noindex")
        self.repo.write("tools/paid-desk.html", page(ONE_LINER, noindex=False))
        self.repo.write("tools/free-desk.html", page(ONE_LINER, noindex=False))
        self.repo.commit("flip both")
        result = self._evaluate(base)
        self.assertEqual(result.step_order[0], "enrich_fast_track_before_flip")
        self.assertIn("paid-desk", result.prepared_fast_track)
        self.assertNotIn("free-desk", result.prepared_fast_track)
        self.assertFalse(any("paid-desk" in item for item in result.blocks), result.blocks)
        self.assertFalse(any("free-desk" in item for item in result.blocks), result.blocks)
        self.assertTrue(any("free-desk" in item and "flips from noindex" in item for item in result.reports), result.reports)
        self.assertTrue(any("paid-desk" in item and "Fast-Track" in item for item in result.reports), result.reports)

    def test_build_indexes_tool_pages_and_does_not_apply_the_thin_rule(self) -> None:
        # The Nov 4 thin-page rule is gone. The build lists tool pages except
        # Kagi Search and does not re-apply data/noindex_list.json.
        site = (ROOT / "build_site.py").read_text(encoding="utf-8")
        self.assertNotIn("def apply_thin_page_rule", site)
        self.assertNotIn("NEW_TOOL_CAP", site)
        self.assertNotIn("THIN_WORDS", site)
        self.assertNotIn("build_noindex_list", site)
        self.assertIn("publish_tool_pages", site)
        extras = (ROOT / "build_extras.py").read_text(encoding="utf-8")
        self.assertIn("KAGI_TOOL_ID=5699", extras)
        hold = (ROOT / "index_hold.py").read_text(encoding="utf-8")
        self.assertLess(hold.index("enrich_fast_track_before_flip"), hold.index("return held"))
        self.assertLess(hold.index("prepare_before_index()"), hold.index("return held"))
        recheck = (ROOT / "scripts" / "recheck.py").read_text(encoding="utf-8")
        self.assertIn("scripts/guards/listing_quality_gate.py", recheck)
        pipeline = (ROOT / "scripts" / "morning_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("listing_quality", pipeline)
        guard = (ROOT / "scripts" / "guardrails" / "pr_check.py").read_text(encoding="utf-8")
        self.assertIn("listing_quality_gate", guard)
        workflow = (ROOT / ".github" / "workflows" / "guardrails.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/guards/listing_quality_gate.py", workflow)
        self.assertNotIn("lint_seo_terms", (ROOT / "scripts" / "guards" / "listing_quality_gate.py").read_text(encoding="utf-8"))


class GrandfatherTests(unittest.TestCase):
    def test_unchanged_catalog_does_not_block(self) -> None:
        result = gate.evaluate(ROOT, "HEAD", "HEAD")
        self.assertEqual(result.blocks, [])
        self.assertEqual(result.exit_code, 0)


if __name__ == "__main__":
    unittest.main()
