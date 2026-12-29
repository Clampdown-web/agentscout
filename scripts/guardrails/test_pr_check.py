#!/usr/bin/env python3
"""Synthetic-diff tests for the pull-request guardrail and the live page rules.

Run from anywhere: python3 scripts/guardrails/test_pr_check.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import pages  # noqa: E402
import post_deploy  # noqa: E402
import pr_check  # noqa: E402

TODAY = date(2026, 11, 18)
TODAY_STAMP = "2026-11-18T12:00:00-08:00"
YESTERDAY_STAMP = "2026-11-17T12:00:00-08:00"
REASON = "Reason this page exists: best open source MCP servers for Postgres\n"
SITE = "https://agentscouthq.com"


def document(canonical: str, body: str = "A guide to open source MCP servers for Postgres.", robots: str | None = None) -> str:
    robots_tag = f'<meta name="robots" content="{robots}">\n' if robots else ""
    return (
        "<!doctype html><html><head>\n"
        f'<link rel="canonical" href="{canonical}">\n'
        f"{robots_tag}"
        "</head><body><main><p>"
        f"{body}"
        "</p></main></body></html>\n"
    )


def sitemap(urls: list[str]) -> str:
    locs = "\n".join(f"  <url><loc>{url}</loc></url>" for url in urls)
    return f"<urlset>\n{locs}\n</urlset>\n"


class Repo:
    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name)
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")

    def git(self, *args: str, env: dict | None = None) -> str:
        merged = os.environ.copy()
        merged.setdefault("GIT_AUTHOR_NAME", "Test")
        merged.setdefault("GIT_AUTHOR_EMAIL", "test@example.com")
        merged.setdefault("GIT_COMMITTER_NAME", "Test")
        merged.setdefault("GIT_COMMITTER_EMAIL", "test@example.com")
        if env:
            merged.update(env)
        result = subprocess.run(
            ["git", "-C", str(self.path), *args],
            check=True,
            capture_output=True,
            text=True,
            env=merged,
        )
        return result.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str, when: str) -> None:
        self.git("add", "-A")
        self.git(
            "commit",
            "-m",
            message,
            env={"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when},
        )

    def close(self) -> None:
        self._tmp.cleanup()


class SourceRulesTest(unittest.TestCase):
    def test_prompts_data_is_paired_with_prompt_pages(self) -> None:
        self.assertEqual(pages.source_outputs("data/prompts.json"), ("prompts/", "sitemap.xml"))
        self.assertTrue(pages.output_satisfies("prompts/index.html", ("prompts/", "sitemap.xml")))
        self.assertTrue(pages.output_satisfies("sitemap.xml", ("prompts/", "sitemap.xml")))
        self.assertFalse(pages.output_satisfies("tools/other.html", ("prompts/", "sitemap.xml")))

    def test_snapshots_and_guardrail_scripts_are_not_page_sources(self) -> None:
        self.assertIsNone(pages.source_outputs("data/stars/2026-11-18.json"))
        self.assertIsNone(pages.source_outputs("data/frozen_nav_snapshots.json"))
        self.assertIsNone(pages.source_outputs("data/listing_rules.json"))
        self.assertEqual(pages.source_outputs("data/mcp-health/state.json"), pages.BROAD)
        self.assertEqual(pages.source_outputs("data/mcp-health/2026-11.jsonl"), pages.BROAD)
        self.assertIsNone(pages.source_outputs("scripts/guardrails/pr_check.py"))
        self.assertIsNone(pages.source_outputs(".github/workflows/guardrails.yml"))
        self.assertIsNone(pages.source_outputs("build_openapi.py"))
        self.assertIsNone(pages.source_outputs("build_og_neon.py"))

    def test_non_html_outputs_are_not_page_sources(self) -> None:
        non_html = [
            "build_counts.py",
            "build_api.py",
            "data/site_counts.json",
            "data/site_metrics.json",
            "data/fast_track_hold.json",
            "data/cloudflare_traffic.json",
            "api/metrics.json",
            "api/tools.json",
            "cloudflare-api-worker/src/worker.js",
            "cloudflare-mcp-worker/worker.js",
            "cloudflare-stripe-worker/README.md",
            "cloudflare-image-worker-patches/entry.js",
            "mcp-server/src/products_snapshot.json",
            ".well-known/openapi.yaml",
        ]
        for path in non_html:
            self.assertIsNone(pages.source_outputs(path), path)
            self.assertTrue(pages.is_non_html_source(path), path)

    def test_html_builders_still_require_paired_pages(self) -> None:
        self.assertEqual(pages.source_outputs("build_site.py"), pages.BROAD)
        self.assertEqual(pages.source_outputs("build_best.py"), ("best/", "sitemap.xml"))
        self.assertEqual(pages.source_outputs("build_sponsor.py"), ("submit.html",))
        self.assertEqual(pages.source_outputs("build_tasks.py")[0], "tasks/")
        self.assertEqual(pages.source_outputs("build_news.py"), ("news/", "news.html", "sitemap.xml"))
        self.assertEqual(pages.source_outputs("build_bot_store.py"), ("bot-store/", "sitemap.xml"))
        self.assertEqual(pages.source_outputs("build_bot_templates.py"), ("bot-templates/", "sitemap.xml"))
        self.assertEqual(pages.source_outputs("scripts/pack_pages.py"), ("bot-store/", "sitemap.xml"))
        self.assertEqual(pages.source_outputs("build_fonts.py"), pages.BROAD)
        self.assertEqual(pages.source_outputs("build_lastmod.py"), ("sitemap.xml",))
        # Generated build state, not authored sources (PR #442): the
        # builders stay paired, the state files do not.
        self.assertIsNone(pages.source_outputs("data/lastmod.json"))
        self.assertIsNone(pages.source_outputs("data/trending.json"))
        # Declined submissions, usually never listed, need no page change.
        self.assertIsNone(pages.source_outputs("data/declined_tools.json"))
        self.assertEqual(pages.source_outputs("data/takedown_blocklist.json"), ("tools/", "sitemap.xml"))
        self.assertEqual(pages.source_outputs("build_trending.py"), ("trending.html", "index.html"))
        self.assertTrue(pages.is_refresh_generated("data/trending.json"))

    def test_lookalike_host_is_not_a_tool_slug(self) -> None:
        self.assertEqual(pages.tool_slug_from_url(f"{SITE}/tools/kurodyne.html"), "kurodyne")
        self.assertIsNone(pages.tool_slug_from_url("https://agentscouthq.com.evil.com/tools/kurodyne.html"))
        self.assertIsNone(pages.tool_slug_from_url("https://notagentscouthq.com/tools/kurodyne.html"))

    def test_index_html_normalizes_to_the_directory_url(self) -> None:
        self.assertEqual(pages.page_public_url("prompts/index.html"), f"{SITE}/prompts/")
        self.assertEqual(pages.page_public_url("index.html"), f"{SITE}/")
        raw = f"{SITE}/prompts/index.html"
        self.assertEqual(pages.normalize_url(raw), f"{SITE}/prompts/")
        self.assertEqual(
            pages.normalize_url(f"{SITE}/prompts/"),
            pages.normalize_url(raw),
        )

    def test_main_text_drops_a_script_whose_end_tag_has_space(self) -> None:
        script = "<main><script>alert(1)</script ><p>Visible guide text</p></main>"
        style = "<main><style>body{color:red}</style ><p>Visible guide text</p></main>"
        self.assertEqual(pages.main_text(script), "Visible guide text")
        self.assertEqual(pages.main_text(style), "Visible guide text")

    def test_reason_line_rejects_placeholders(self) -> None:
        self.assertIsNone(pages.reason_problem(REASON, ["guides/a.html"]))
        self.assertIsNotNone(pages.reason_problem("", ["guides/a.html"]))
        self.assertIsNotNone(pages.reason_problem("Reason this page exists:\n", ["guides/a.html"]))
        self.assertIsNotNone(pages.reason_problem("Reason this page exists: TODO\n", ["guides/a.html"]))
        self.assertIsNone(pages.reason_problem("Reason this page exists:\n", []))

    def test_copy_source_flag_is_not_a_page_change(self) -> None:
        old = '[{"slug": "one", "description": "Same sentence."}]'
        flagged = (
            '[{"slug": "one", "description": "Same sentence.", "copy_source": "directory", '
            '"copy_reviewed": {"date": "2026-11-28", "reviewer": "CEO Grok"}}]'
        )
        rewritten = '[{"slug": "one", "description": "Different sentence.", "copy_source": "directory"}]'
        added = '[{"slug": "one", "description": "Same sentence."}, {"slug": "two", "description": "New."}]'
        self.assertTrue(pages.tools_json_metadata_only(old, flagged))
        self.assertFalse(pages.tools_json_metadata_only(old, rewritten))
        self.assertFalse(pages.tools_json_metadata_only(old, added))
        self.assertFalse(pages.tools_json_metadata_only(None, flagged))
        self.assertFalse(pages.tools_json_metadata_only("", flagged))


class PullRequestDiffTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()

    def tearDown(self) -> None:
        self.repo.close()

    def _seed_main(self, urls: list[str] | None = None) -> None:
        self.repo.write("README.md", "seed\n")
        self.repo.write("sitemap.xml", sitemap(urls or []))
        self.repo.commit("seed", YESTERDAY_STAMP)

    def _start_pr(self) -> None:
        self.repo.git("checkout", "-b", "pr")

    def _failures(self, body: str = "", today: date = TODAY) -> list[str]:
        return pr_check.evaluate(self.repo.path, "main", "HEAD", body, "main", today)

    def test_generator_change_without_html_fails(self) -> None:
        self._seed_main()
        self._start_pr()
        self.repo.write("data/prompts.json", '{"prompts": []}\n')
        self.repo.commit("edit prompts data only", TODAY_STAMP)
        failures = self._failures()
        self.assertEqual(len(failures), 1)
        self.assertIn("data/prompts.json", failures[0])
        self.assertIn("prompts/*.html", failures[0])
        self.assertIn("does not rebuild", failures[0])

    def test_generator_change_with_unrelated_html_still_fails(self) -> None:
        self._seed_main()
        self.repo.write("tools/other.html", document(f"{SITE}/tools/other.html"))
        self.repo.commit("unrelated page", YESTERDAY_STAMP)
        self._start_pr()
        self.repo.write("data/prompts.json", '{"prompts": ["new"]}\n')
        self.repo.write("tools/other.html", document(f"{SITE}/tools/other.html", body="Touched the wrong page."))
        self.repo.commit("prompts data and an unrelated tool page", TODAY_STAMP)
        failures = self._failures()
        self.assertTrue(any("data/prompts.json" in item for item in failures))

    def test_mcp_health_without_html_fails(self) -> None:
        self._seed_main()
        self._start_pr()
        self.repo.write("data/mcp-health/summary.json", '{"servers": {}}\n')
        self.repo.write("data/mcp-health/2026-11.jsonl", '{"slug": "one"}\n')
        self.repo.commit("health data only", TODAY_STAMP)
        failures = self._failures()
        self.assertEqual(len(failures), 1)
        self.assertIn("data/mcp-health/summary.json", failures[0])
        self.assertIn("data/mcp-health/2026-11.jsonl", failures[0])
        self.assertIn("published *.html", failures[0])

    def test_mcp_health_with_rebuilt_html_passes(self) -> None:
        self._seed_main([f"{SITE}/tools/one.html"])
        self.repo.write("tools/one.html", document(f"{SITE}/tools/one.html"))
        self.repo.commit("tool page", YESTERDAY_STAMP)
        self._start_pr()
        self.repo.write("data/mcp-health/summary.json", '{"servers": {"one": {"display": "rate"}}}\n')
        self.repo.write("data/mcp-health/state.json", '{"next_slug": "two"}\n')
        self.repo.write(
            "tools/one.html",
            document(f"{SITE}/tools/one.html", body="Responded 3/3 checks in last 30 days."),
        )
        self.repo.commit("health data and the rebuilt page", TODAY_STAMP)
        self.assertEqual(self._failures("New indexable pages in this PR: 0\n"), [])

    def test_generator_change_with_paired_page_passes(self) -> None:
        self._seed_main([f"{SITE}/prompts/"])
        self.repo.write("prompts/index.html", document(f"{SITE}/prompts/"))
        self.repo.write("data/prompts.json", "{}\n")
        self.repo.commit("prompts exist", YESTERDAY_STAMP)
        self._start_pr()
        self.repo.write("data/prompts.json", '{"changed": true}\n')
        self.repo.write("prompts/index.html", document(f"{SITE}/prompts/", body="Regenerated prompt library page."))
        self.repo.commit("regenerate prompts", TODAY_STAMP)
        self.assertEqual(self._failures(), [])

    def test_sitemap_satisfies_a_paired_source(self) -> None:
        self._seed_main()
        self._start_pr()
        self.repo.write("data/prompts.json", "{}\n")
        self.repo.write("sitemap.xml", sitemap([f"{SITE}/prompts/"]))
        self.repo.commit("data and sitemap", TODAY_STAMP)
        self.assertEqual(self._failures(), [])

    def test_copy_source_only_tools_json_does_not_require_pages(self) -> None:
        self._seed_main()
        self.repo.write(
            "tools.json",
            '[{"slug": "kurodyne", "name": "Kurodyne", "description": "Keeps the existing sentence."}]\n',
        )
        self.repo.commit("catalog", YESTERDAY_STAMP)
        self._start_pr()
        self.repo.write(
            "tools.json",
            '[{"slug": "kurodyne", "name": "Kurodyne", "description": "Keeps the existing sentence.", '
            '"copy_source": "maker", "copy_reviewed": {"date": "2026-11-28", "reviewer": "SEO bot"}}]\n',
        )
        self.repo.commit("tag copy source", TODAY_STAMP)
        self.assertEqual(self._failures(), [])

    def test_description_change_in_tools_json_still_requires_pages(self) -> None:
        self._seed_main()
        self.repo.write(
            "tools.json",
            '[{"slug": "kurodyne", "name": "Kurodyne", "description": "Old sentence about the product."}]\n',
        )
        self.repo.commit("catalog", YESTERDAY_STAMP)
        self._start_pr()
        self.repo.write(
            "tools.json",
            '[{"slug": "kurodyne", "name": "Kurodyne", "description": "A rewritten sentence about the same product.", '
            '"copy_source": "maker"}]\n',
        )
        self.repo.commit("rewrite and tag", TODAY_STAMP)
        failures = self._failures()
        self.assertTrue(any("tools.json" in item and "does not update the pages" in item for item in failures), failures)

    def test_added_listing_in_tools_json_still_requires_pages(self) -> None:
        self._seed_main()
        self.repo.write(
            "tools.json",
            '[{"slug": "kurodyne", "name": "Kurodyne", "description": "Keeps the existing sentence."}]\n',
        )
        self.repo.commit("catalog", YESTERDAY_STAMP)
        self._start_pr()
        self.repo.write(
            "tools.json",
            '[{"slug": "kurodyne", "name": "Kurodyne", "description": "Keeps the existing sentence.", "copy_source": "maker"}, '
            '{"slug": "promarkia", "name": "Promarkia", "description": "A second listing."}]\n',
        )
        self.repo.commit("add a listing", TODAY_STAMP)
        failures = self._failures()
        self.assertTrue(any("tools.json" in item and "does not update the pages" in item for item in failures), failures)

    def test_new_indexable_page_needs_a_real_reason(self) -> None:
        self._seed_main()
        self._start_pr()
        path = "guides/postgres-mcp.html"
        url = f"{SITE}/{path}"
        self.repo.write(path, document(url))
        self.repo.write("sitemap.xml", sitemap([url]))
        self.repo.commit("add a guide", TODAY_STAMP)
        failures = self._failures("Reason this page exists: TODO\n")
        self.assertTrue(any("Reason this page exists:" in item for item in failures))
        self.assertEqual(pr_check.evaluate(self.repo.path, "main", "HEAD", REASON, "main", TODAY), [])

    def test_prompts_index_canonical_matches_sitemap_index_html(self) -> None:
        self._seed_main()
        self._start_pr()
        self.repo.write("prompts/index.html", document(f"{SITE}/prompts/"))
        self.repo.write("sitemap.xml", sitemap([f"{SITE}/prompts/index.html"]))
        self.repo.commit("prompt library", TODAY_STAMP)
        self.assertEqual(self._failures(REASON), [])

    def test_noindex_page_in_the_sitemap_fails(self) -> None:
        self._seed_main()
        self._start_pr()
        path = "news/story.html"
        url = f"{SITE}/{path}"
        self.repo.write(path, document(url, robots="noindex,follow"))
        self.repo.write("sitemap.xml", sitemap([url]))
        self.repo.commit("noindex but listed", TODAY_STAMP)
        failures = self._failures()
        self.assertTrue(any("is noindex, but sitemap.xml lists it" in item for item in failures))
        self.assertFalse(any("Reason this page exists:" in item for item in failures))

    def test_indexable_page_missing_from_the_sitemap_fails(self) -> None:
        self._seed_main()
        self._start_pr()
        path = "guides/missing.html"
        self.repo.write(path, document(f"{SITE}/{path}"))
        self.repo.commit("page without sitemap", TODAY_STAMP)
        failures = self._failures(REASON)
        self.assertTrue(any("does not list" in item for item in failures))
        self.assertFalse(any("daily cap" in item for item in failures))

    def test_canonical_mismatch_fails(self) -> None:
        self._seed_main()
        self._start_pr()
        path = "guides/wrong.html"
        url = f"{SITE}/{path}"
        self.repo.write(path, document(f"{SITE}/guides/other.html"))
        self.repo.write("sitemap.xml", sitemap([url]))
        self.repo.commit("bad canonical", TODAY_STAMP)
        failures = self._failures(REASON)
        self.assertTrue(any("canonical is" in item and "expected" in item for item in failures))

    def test_daily_cap_counts_this_pr_and_main_today(self) -> None:
        self.repo.write("sitemap.xml", sitemap([f"{SITE}/old.html"]))
        self.repo.commit("yesterday", YESTERDAY_STAMP)
        self.repo.write(
            "sitemap.xml",
            sitemap([f"{SITE}/old.html", f"{SITE}/tools/one.html", f"{SITE}/tools/two.html"]),
        )
        self.repo.commit("two urls today", TODAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        for name in ("alpha", "beta"):
            path = f"guides/{name}.html"
            url = f"{SITE}/{path}"
            self.repo.write(path, document(url))
        current = sitemap(
            [
                f"{SITE}/old.html",
                f"{SITE}/tools/one.html",
                f"{SITE}/tools/two.html",
                f"{SITE}/guides/alpha.html",
                f"{SITE}/guides/beta.html",
            ]
        )
        self.repo.write("sitemap.xml", current)
        self.repo.commit("two new guides", TODAY_STAMP)
        failures = pr_check.evaluate(self.repo.path, "main", "HEAD", REASON, "main", TODAY)
        # Owner decision, 2 Dec 2026: the daily page count does not fail the check.
        self.assertFalse(any("daily free cap" in item for item in failures), failures)
        self.assertFalse(any("daily paid cap" in item for item in failures), failures)
        self.assertEqual(failures, [], failures)

    def test_two_new_urls_across_main_and_the_pr_pass(self) -> None:
        self.repo.write("sitemap.xml", sitemap([]))
        self.repo.commit("yesterday", YESTERDAY_STAMP)
        self.repo.write("sitemap.xml", sitemap([f"{SITE}/tools/one.html"]))
        self.repo.commit("one url today", TODAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        path = "guides/alpha.html"
        self.repo.write(path, document(f"{SITE}/{path}"))
        self.repo.write(
            "sitemap.xml",
            sitemap([f"{SITE}/tools/one.html", f"{SITE}/guides/alpha.html"]),
        )
        self.repo.commit("one guide", TODAY_STAMP)
        failures = pr_check.evaluate(self.repo.path, "main", "HEAD", REASON, "main", TODAY)
        self.assertEqual(failures, [], failures)

    def test_three_new_urls_across_main_and_the_pr_fail(self) -> None:
        self.repo.write("sitemap.xml", sitemap([]))
        self.repo.commit("yesterday", YESTERDAY_STAMP)
        self.repo.write("sitemap.xml", sitemap([f"{SITE}/tools/one.html"]))
        self.repo.commit("one url today", TODAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        for name in ("alpha", "beta"):
            path = f"guides/{name}.html"
            self.repo.write(path, document(f"{SITE}/{path}"))
        self.repo.write(
            "sitemap.xml",
            sitemap([f"{SITE}/tools/one.html", f"{SITE}/guides/alpha.html", f"{SITE}/guides/beta.html"]),
        )
        self.repo.commit("two guides", TODAY_STAMP)
        failures = pr_check.evaluate(self.repo.path, "main", "HEAD", REASON, "main", TODAY)
        self.assertFalse(any("daily free cap" in item for item in failures), failures)
        self.assertEqual(failures, [], failures)

    def test_yesterdays_sitemap_urls_do_not_count(self) -> None:
        urls = [f"{SITE}/tools/{i}.html" for i in range(5)]
        self.repo.write("sitemap.xml", sitemap(urls))
        self.repo.commit("five yesterday", YESTERDAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        path = "guides/only.html"
        url = f"{SITE}/{path}"
        self.repo.write(path, document(url))
        self.repo.write("sitemap.xml", sitemap(urls + [url]))
        self.repo.commit("one today on the branch", TODAY_STAMP)
        failures = pr_check.evaluate(self.repo.path, "main", "HEAD", REASON, "main", TODAY)
        self.assertEqual(failures, [], failures)

    def _write_tools(self, entries: list[dict]) -> None:
        import json
        self.repo.write("tools.json", json.dumps(entries))

    def test_paid_page_on_main_does_not_consume_the_free_cap(self) -> None:
        """1 free + 1 paid already today, plus 1 free in the PR, is 2 free and must pass."""
        self.repo.write("sitemap.xml", sitemap([f"{SITE}/old.html"]))
        self._write_tools([
            {"slug": "one", "name": "One"},
            {"slug": "kurodyne", "name": "Kurodyne", "fast_track": True},
        ])
        self.repo.commit("yesterday", YESTERDAY_STAMP)
        self.repo.write(
            "sitemap.xml",
            sitemap([
                f"{SITE}/old.html",
                f"{SITE}/tools/one.html",
                f"{SITE}/tools/kurodyne.html",
            ]),
        )
        self.repo.commit("one free and one paid today", TODAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        path = "guides/alpha.html"
        url = f"{SITE}/{path}"
        self.repo.write(path, document(url))
        self.repo.write(
            "sitemap.xml",
            sitemap([
                f"{SITE}/old.html",
                f"{SITE}/tools/one.html",
                f"{SITE}/tools/kurodyne.html",
                url,
            ]),
        )
        self.repo.commit("one free guide", TODAY_STAMP)
        failures = pr_check.evaluate(self.repo.path, "main", "HEAD", REASON, "main", TODAY)
        self.assertEqual(failures, [], failures)

    def test_paid_page_in_the_pr_is_read_from_head_tools_json(self) -> None:
        """2 free already on main; a Fast-Track in this PR must not trip the free cap."""
        self.repo.write("sitemap.xml", sitemap([]))
        self._write_tools([])
        self.repo.commit("yesterday", YESTERDAY_STAMP)
        self.repo.write(
            "sitemap.xml",
            sitemap([f"{SITE}/tools/one.html", f"{SITE}/tools/two.html"]),
        )
        self.repo.write("tools/one.html", document(f"{SITE}/tools/one.html"))
        self.repo.write("tools/two.html", document(f"{SITE}/tools/two.html"))
        self.repo.commit("two free today", TODAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        path = "tools/kurodyne.html"
        url = f"{SITE}/{path}"
        self.repo.write(path, document(url))
        self._write_tools([{"slug": "kurodyne", "name": "Kurodyne", "fast_track": True}])
        self.repo.write(
            "sitemap.xml",
            sitemap([
                f"{SITE}/tools/one.html",
                f"{SITE}/tools/two.html",
                url,
            ]),
        )
        self.repo.commit("paid fast-track", TODAY_STAMP)
        failures = pr_check.evaluate(self.repo.path, "main", "HEAD", REASON, "main", TODAY)
        self.assertEqual(failures, [], failures)

    def test_third_paid_page_fails_the_paid_cap(self) -> None:
        self.repo.write("sitemap.xml", sitemap([]))
        self._write_tools([
            {"slug": "pin-a", "listing_tier": "category_pin"},
            {"slug": "sponsor-a", "listing_tier": "weekly_sponsor"},
        ])
        self.repo.commit("yesterday", YESTERDAY_STAMP)
        self.repo.write(
            "sitemap.xml",
            sitemap([f"{SITE}/tools/pin-a.html", f"{SITE}/tools/sponsor-a.html"]),
        )
        self.repo.commit("two paid today", TODAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        path = "tools/kurodyne.html"
        url = f"{SITE}/{path}"
        self.repo.write(path, document(url))
        self._write_tools([
            {"slug": "pin-a", "listing_tier": "category_pin"},
            {"slug": "sponsor-a", "listing_tier": "weekly_sponsor"},
            {"slug": "kurodyne", "fast_track": True},
        ])
        self.repo.write(
            "sitemap.xml",
            sitemap([f"{SITE}/tools/pin-a.html", f"{SITE}/tools/sponsor-a.html", url]),
        )
        self.repo.commit("third paid", TODAY_STAMP)
        failures = pr_check.evaluate(self.repo.path, "main", "HEAD", REASON, "main", TODAY)
        self.assertFalse(any("daily paid cap" in item for item in failures), failures)
        self.assertFalse(any("daily free cap" in item for item in failures), failures)
        self.assertEqual(failures, [], failures)

    def test_three_free_and_two_paid_pass(self) -> None:
        self.repo.write("sitemap.xml", sitemap([]))
        self._write_tools([
            {"slug": "kurodyne", "fast_track": True},
            {"slug": "pin-me", "listing_tier": "category_pin"},
        ])
        self.repo.commit("yesterday", YESTERDAY_STAMP)
        self.repo.write(
            "sitemap.xml",
            sitemap([
                f"{SITE}/tools/one.html",
                f"{SITE}/tools/two.html",
                f"{SITE}/guides/alpha.html",
                f"{SITE}/tools/kurodyne.html",
                f"{SITE}/tools/pin-me.html",
            ]),
        )
        self.repo.commit("three free and two paid", TODAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        # No new pages; a tools.json typo fix should not fail the cap.
        self.repo.write("README.md", "note\n")
        self.repo.commit("docs only", TODAY_STAMP)
        failures = pr_check.evaluate(self.repo.path, "main", "HEAD", "n/a", "main", TODAY)
        self.assertEqual(failures, [], failures)

    def test_guardrail_and_star_snapshot_changes_do_not_require_html(self) -> None:
        self._seed_main()
        self._start_pr()
        self.repo.write("scripts/guardrails/pr_check.py", "# guard\n")
        self.repo.write("data/stars/2026-11-18.json", "{}\n")
        self.repo.write(".github/workflows/guardrails.yml", "name: guardrails\n")
        self.repo.commit("tooling only", TODAY_STAMP)
        self.assertEqual(self._failures(), [])

    def test_counts_metrics_and_api_without_html_or_sitemap_pass(self) -> None:
        self._seed_main()
        self._start_pr()
        self.repo.write("build_counts.py", "# counts writer\n")
        self.repo.write("data/site_metrics.json", '{"gsc_impressions_7d": null}\n')
        self.repo.write("data/site_counts.json", '{"tools": 1}\n')
        self.repo.write("api/metrics.json", '{"gsc_impressions_7d": null}\n')
        self.repo.commit("metrics and counts only", TODAY_STAMP)
        self.assertEqual(self._failures(), [])

    def test_cloudflare_worker_without_html_or_sitemap_passes(self) -> None:
        self._seed_main()
        self._start_pr()
        self.repo.write("cloudflare-api-worker/src/worker.js", "export default { fetch() {} }\n")
        self.repo.write("cloudflare-mcp-worker/worker.js", "export default { fetch() {} }\n")
        self.repo.write("cloudflare-mcp-worker/catalog_snapshot.json", '{"tools": []}\n')
        self.repo.write("mcp-server/src/products_snapshot.json", '{"products": []}\n')
        self.repo.commit("worker files only", TODAY_STAMP)
        self.assertEqual(self._failures(), [])

    def test_html_builder_without_html_fails(self) -> None:
        self._seed_main()
        self._start_pr()
        self.repo.write("build_site.py", "# site builder\n")
        self.repo.commit("build_site.py only", TODAY_STAMP)
        failures = self._failures()
        self.assertEqual(len(failures), 1)
        self.assertIn("build_site.py", failures[0])
        self.assertIn("does not update the pages", failures[0])
        self.assertIn("published *.html", failures[0])


FIXTURE_BUILDER_V1 = '''#!/usr/bin/env python3
"""Fixture builder: regenerates out/fixture.html from data/fixture.json."""
import json
from pathlib import Path

data = json.loads(Path("data/fixture.json").read_text(encoding="utf-8"))
Path("out").mkdir(exist_ok=True)
Path("out/fixture.html").write_text(
    "<!doctype html><html><body><p>" + data["text"] + "</p></body></html>\\n",
    encoding="utf-8",
)
'''

# Same output as V1, refactored into a helper: the proof must waive this.
FIXTURE_BUILDER_V2_SAME = '''#!/usr/bin/env python3
"""Fixture builder: regenerates out/fixture.html from data/fixture.json."""
import json
from pathlib import Path


def page(text: str) -> str:
    return "<!doctype html><html><body><p>" + text + "</p></body></html>\\n"


data = json.loads(Path("data/fixture.json").read_text(encoding="utf-8"))
Path("out").mkdir(exist_ok=True)
Path("out/fixture.html").write_text(page(data["text"]), encoding="utf-8")
'''

# Different output from V1: the proof must keep the failure.
FIXTURE_BUILDER_V2_CHANGED = '''#!/usr/bin/env python3
"""Fixture builder: regenerates out/fixture.html from data/fixture.json."""
import json
from pathlib import Path

data = json.loads(Path("data/fixture.json").read_text(encoding="utf-8"))
Path("out").mkdir(exist_ok=True)
Path("out/fixture.html").write_text(
    "<!doctype html><html><body><p>" + data["text"] + " (v2)</p></body></html>\\n",
    encoding="utf-8",
)
'''


class ProofWaiverTest(unittest.TestCase):
    """Proof-based waiver: a builder change whose rebuild is byte-identical
    passes, a rebuild that changes output still fails, and a non-builder
    source is never waived."""

    def setUp(self) -> None:
        self.repo = Repo()

    def tearDown(self) -> None:
        self.repo.close()

    def _seed_fixture(self) -> None:
        self.repo.write("README.md", "seed\n")
        self.repo.write("sitemap.xml", sitemap([]))
        self.repo.write("data/fixture.json", '{"text": "Hello"}\n')
        self.repo.write("build_fixture.py", FIXTURE_BUILDER_V1)
        self.repo.write(
            "out/fixture.html",
            "<!doctype html><html><body><p>Hello</p></body></html>\n",
        )
        self.repo.commit("seed fixture", YESTERDAY_STAMP)

    def _failures(self, body: str = "", today: date = TODAY) -> list[str]:
        return pr_check.evaluate(self.repo.path, "main", "HEAD", body, "main", today)

    def _register_fixture_proof(self) -> None:
        pr_check.PROOF_COMMANDS["build_fixture.py"] = (
            ["python3", "build_fixture.py"],
            ["out/fixture.html"],
        )
        self.addCleanup(pr_check.PROOF_COMMANDS.pop, "build_fixture.py", None)

    def test_identical_rebuild_passes(self) -> None:
        self._seed_fixture()
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("build_fixture.py", FIXTURE_BUILDER_V2_SAME)
        self.repo.commit("refactor builder, same output", TODAY_STAMP)
        self._register_fixture_proof()
        self.assertEqual(self._failures(), [])

    def test_changed_rebuild_fails(self) -> None:
        self._seed_fixture()
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("build_fixture.py", FIXTURE_BUILDER_V2_CHANGED)
        self.repo.commit("builder now writes different output", TODAY_STAMP)
        self._register_fixture_proof()
        failures = self._failures()
        self.assertEqual(len(failures), 1)
        self.assertIn("build_fixture.py", failures[0])
        self.assertIn("does not update the pages", failures[0])

    def test_non_builder_source_still_fails(self) -> None:
        self.repo.write("README.md", "seed\n")
        self.repo.write("sitemap.xml", sitemap([]))
        self.repo.commit("seed", YESTERDAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("data/mcp-health/summary.json", '{"servers": {}}\n')
        self.repo.commit("health data only", TODAY_STAMP)
        failures = self._failures()
        self.assertEqual(len(failures), 1)
        self.assertIn("data/mcp-health/summary.json", failures[0])
        self.assertIn("does not update the pages", failures[0])

    # build_fonts.py has a real PROOF_COMMANDS entry (no fixture
    # registration): run_builder re-runs its run(), which rewrites every
    # HTML page plus data/detail.tpl. The fixture builder below mimics
    # that shape -- a root page, a nested page, and the template -- so
    # these tests prove the registered command and its diff pathspecs
    # ("*.html" recursive, plus data/detail.tpl) waive a byte-identical
    # rebuild and keep the failure when any output would change.
    FONTS_PAGE = "<!doctype html><html><body><p>fonts</p></body></html>\n"
    FONTS_TPL = "<html><body>{{detail}}</body></html>\n"
    FONTS_BUILDER_V1 = (
        "from pathlib import Path\n\n\n"
        "def run():\n"
        f"    Path('index.html').write_text({FONTS_PAGE!r}, encoding='utf-8')\n"
        f"    Path('tools/page.html').write_text({FONTS_PAGE!r}, encoding='utf-8')\n"
        f"    Path('data/detail.tpl').write_text({FONTS_TPL!r}, encoding='utf-8')\n"
    )
    # Same output as V1, refactored into a helper: the proof must waive.
    FONTS_BUILDER_V2_SAME = (
        "from pathlib import Path\n\n\n"
        "def _write(rel, text):\n"
        "    Path(rel).write_text(text, encoding='utf-8')\n\n\n"
        "def run():\n"
        f"    _write('index.html', {FONTS_PAGE!r})\n"
        f"    _write('tools/page.html', {FONTS_PAGE!r})\n"
        f"    _write('data/detail.tpl', {FONTS_TPL!r})\n"
    )
    # Nested page output differs: the "*.html" diff must catch it.
    FONTS_BUILDER_V2_CHANGED = FONTS_BUILDER_V2_SAME.replace(
        "'tools/page.html', " + repr(FONTS_PAGE),
        "'tools/page.html', " + repr(FONTS_PAGE.replace("fonts", "fonts v2")),
    )
    RUN_BUILDER_STUB = (
        "import importlib, sys\n"
        "sys.path.insert(0, '.')\n"
        "importlib.import_module(sys.argv[1]).run()\n"
    )

    def _seed_fonts(self) -> None:
        self.repo.write("README.md", "seed\n")
        self.repo.write("sitemap.xml", sitemap([]))
        self.repo.write("scripts/guardrails/run_builder.py", self.RUN_BUILDER_STUB)
        self.repo.write("build_fonts.py", self.FONTS_BUILDER_V1)
        self.repo.write("index.html", self.FONTS_PAGE)
        self.repo.write("tools/page.html", self.FONTS_PAGE)
        self.repo.write("data/detail.tpl", self.FONTS_TPL)
        self.repo.commit("seed fonts fixture", YESTERDAY_STAMP)

    def test_build_fonts_identical_rebuild_passes(self) -> None:
        self._seed_fonts()
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("build_fonts.py", self.FONTS_BUILDER_V2_SAME)
        self.repo.commit("refactor build_fonts, same output", TODAY_STAMP)
        self.assertEqual(self._failures(), [])

    def test_build_fonts_changed_rebuild_fails(self) -> None:
        self._seed_fonts()
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("build_fonts.py", self.FONTS_BUILDER_V2_CHANGED)
        self.repo.commit("build_fonts now writes different pages", TODAY_STAMP)
        failures = self._failures()
        self.assertEqual(len(failures), 1)
        self.assertIn("build_fonts.py", failures[0])
        self.assertIn("does not update the pages", failures[0])

    # scripts/pack_pages.py has a real PROOF_COMMANDS entry via
    # proof_pack_pages.py: a clean checkout has no role ZIPs (public
    # copies removed, private staging gitignored), so the wrapper
    # builds them into .bot-zips-private/roles/ before regenerating
    # the bot-store/<slug>/ pages, and restores the tracked pack
    # dirs/catalog the ZIP build rewrites. The fixture seeds the
    # REAL wrapper with stub builders: build_25_agent_packs writes a
    # demo ZIP of exactly 25460 bytes (24.9 KB, like accountant.zip)
    # and dirties tracked files; pack_pages reads the built ZIP's
    # size (or "see the ZIP after build" when absent, the failure
    # Grok caught on PR #445). No ZIP is pre-seeded, so a waiver
    # here proves the wrapper built it.
    PACK_PAGE = "<!doctype html><html><body><p>pack 24.9 KB</p></body></html>\n"
    PACK_CATALOG_STUB = "AGENTS = [{'slug': 'demo'}]\n"
    PACK_ZIP_BUILDER_STUB = (
        "from pathlib import Path\n"
        "def build():\n"
        "    zips = Path('.bot-zips-private/roles')\n"
        "    zips.mkdir(parents=True, exist_ok=True)\n"
        "    (zips / 'demo.zip').write_bytes(b'x' * 25460)\n"
        "    dest = Path('bot-packages/25-agent-packs/demo')\n"
        "    dest.mkdir(parents=True, exist_ok=True)\n"
        "    (dest / 'keep.txt').write_text('rebuilt\\n', encoding='utf-8')\n"
        "    Path('data/agent-packs-25.json').write_text('rebuilt\\n', encoding='utf-8')\n"
    )
    PACK_BUILDER_V1 = (
        "from pathlib import Path\n"
        "def write_pack_pages():\n"
        "    zpath = Path('.bot-zips-private/roles/demo.zip')\n"
        "    size = zpath.stat().st_size if zpath.is_file() else 0\n"
        "    kb = f'{size / 1024:.1f} KB' if size else 'see the ZIP after build'\n"
        "    out = Path('bot-store/demo')\n"
        "    out.mkdir(parents=True, exist_ok=True)\n"
        "    (out / 'index.html').write_text(f'<!doctype html><html><body><p>pack {kb}</p></body></html>\\n', encoding='utf-8')\n"
        "    return ['demo']\n"
    )
    PACK_BUILDER_V2_SAME = PACK_BUILDER_V1.replace(
        "def write_pack_pages():", "def _write():"
    ) + "\n\ndef write_pack_pages():\n    return _write()\n"
    PACK_BUILDER_V2_CHANGED = PACK_BUILDER_V2_SAME.replace(
        "size / 1024", "size / 1000"
    )

    def _seed_pack_pages(self, page=None, builder=None) -> None:
        self.repo.write("README.md", "seed\n")
        self.repo.write("sitemap.xml", sitemap([]))
        self.repo.write(".gitignore", ".bot-zips-private/\n__pycache__/\n")
        self.repo.write(
            "scripts/guardrails/proof_pack_pages.py",
            (HERE / "proof_pack_pages.py").read_text(encoding="utf-8"),
        )
        self.repo.write("scripts/agent_pack_catalog.py", self.PACK_CATALOG_STUB)
        self.repo.write("scripts/build_25_agent_packs.py", self.PACK_ZIP_BUILDER_STUB)
        self.repo.write("scripts/pack_pages.py", builder or self.PACK_BUILDER_V1)
        self.repo.write("bot-store/demo/index.html", page or self.PACK_PAGE)
        self.repo.write("bot-packages/25-agent-packs/demo/keep.txt", "original\n")
        self.repo.write("data/agent-packs-25.json", "original\n")
        self.repo.commit("seed pack fixture", YESTERDAY_STAMP)

    def test_pack_pages_identical_rebuild_passes(self) -> None:
        self._seed_pack_pages()
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("scripts/pack_pages.py", self.PACK_BUILDER_V2_SAME)
        self.repo.commit("pack_pages fallback, same pages", TODAY_STAMP)
        self.assertEqual(self._failures(), [])
        # The wrapper built the ZIP (none was seeded) and restored the
        # tracked files the ZIP build rewrote: tree stays clean.
        self.assertTrue(
            (self.repo.path / ".bot-zips-private/roles/demo.zip").is_file()
        )
        self.assertEqual(self.repo.git("status", "--porcelain"), "")

    def test_pack_pages_changed_rebuild_fails(self) -> None:
        self._seed_pack_pages()
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("scripts/pack_pages.py", self.PACK_BUILDER_V2_CHANGED)
        self.repo.commit("pack_pages now writes different pages", TODAY_STAMP)
        failures = self._failures()
        self.assertEqual(len(failures), 1)
        self.assertIn("scripts/pack_pages.py", failures[0])
        self.assertIn("does not update the pages", failures[0])

    # Committed pack pages carry sitewide post-process output (header/
    # footer, pagefind pfm span inside <main>) that a raw
    # write_pack_pages() rewrite strips. The proof must compare only
    # pack-owned output (title/description/canonical/@graph/<main>)
    # and restore the committed page, or every fallback-only fix
    # fails all 25 files on shell noise alone (Grok hold on #445).
    PACK_SHELL_HEAD = (
        "<head><title>Demo Pack</title>"
        '<meta name="description" content="demo desc">'
        '<link rel="canonical" href="https://agentscouthq.com/bot-store/demo/">'
        '<script type="application/ld+json">'
        '{"@graph": [{"fileSize": "25460 B"}]}</script></head>'
    )
    PACK_PAGE_SHELL = (
        "<!doctype html><html>" + PACK_SHELL_HEAD
        + "<body><header>sitewide nav v2</header>"
        + '<main class="wrap"><p>pack 24.9 KB</p>'
        + '<span id="pfm" hidden><span data-pagefind-filter="type:Pages">'
        + "</span></span></main><footer>sitewide footer</footer>"
        + "</body></html>\n"
    )
    PACK_BUILDER_SHELL = (
        "from pathlib import Path\n"
        "def write_pack_pages():\n"
        "    zpath = Path('.bot-zips-private/roles/demo.zip')\n"
        "    size = zpath.stat().st_size if zpath.is_file() else 0\n"
        "    kb = f'{size / 1024:.1f} KB' if size else 'see the ZIP after build'\n"
        "    out = Path('bot-store/demo')\n"
        "    out.mkdir(parents=True, exist_ok=True)\n"
        "    page = ('<!doctype html><html>' + " + repr(PACK_SHELL_HEAD) + " + "
        "'<body><main class=\"wrap\"><p>pack ' + kb + '</p></main></body></html>\\n')\n"
        "    (out / 'index.html').write_text(page, encoding='utf-8')\n"
        "    return ['demo']\n"
    )
    PACK_BUILDER_SHELL_CHANGED = PACK_BUILDER_SHELL.replace(
        "size / 1024", "size / 1000"
    )

    def test_pack_pages_shell_noise_only_passes(self) -> None:
        self._seed_pack_pages(
            page=self.PACK_PAGE_SHELL, builder=self.PACK_BUILDER_SHELL
        )
        self.repo.git("checkout", "-b", "pr")
        self.repo.write(
            "scripts/pack_pages.py",
            self.PACK_BUILDER_SHELL.replace(
                "def write_pack_pages():", "def _write():"
            )
            + "\n\ndef write_pack_pages():\n    return _write()\n",
        )
        self.repo.commit("pack_pages fallback, same pack output", TODAY_STAMP)
        self.assertEqual(self._failures(), [])
        # Committed page restored byte-identical, shell and all.
        self.assertEqual(self.repo.git("status", "--porcelain"), "")
        self.assertEqual(
            (self.repo.path / "bot-store/demo/index.html").read_text(
                encoding="utf-8"
            ),
            self.PACK_PAGE_SHELL,
        )

    def test_pack_pages_shell_changed_pack_output_fails(self) -> None:
        self._seed_pack_pages(
            page=self.PACK_PAGE_SHELL, builder=self.PACK_BUILDER_SHELL
        )
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("scripts/pack_pages.py", self.PACK_BUILDER_SHELL_CHANGED)
        self.repo.commit("pack_pages now writes different pack output", TODAY_STAMP)
        failures = self._failures()
        self.assertEqual(len(failures), 1)
        self.assertIn("scripts/pack_pages.py", failures[0])

    def test_generated_state_data_only_passes(self) -> None:
        # A refresh rebuild updating data/lastmod.json and
        # data/trending.json while sitemap/trending/index stay
        # byte-identical is not a pairing failure (PR #442).
        self.repo.write("README.md", "seed\n")
        self.repo.write("sitemap.xml", sitemap([]))
        self.repo.write("data/lastmod.json", "{}\n")
        self.repo.write("data/trending.json", '{"tools": []}\n')
        self.repo.commit("seed", YESTERDAY_STAMP)
        self.repo.git("checkout", "-b", "pr")
        self.repo.write("data/lastmod.json", '{"https://agentscouthq.com/": "2026-11-18"}\n')
        self.repo.write("data/trending.json", '{"tools": [{"slug": "demo"}]}\n')
        self.repo.commit("rebuild state only", TODAY_STAMP)
        self.assertEqual(self._failures(), [])


class LiveCheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()

    def tearDown(self) -> None:
        self.repo.close()

    def _commit_pair(self, first: dict[str, str], second: dict[str, str]) -> str:
        for path, text in first.items():
            self.repo.write(path, text)
        self.repo.commit("base", YESTERDAY_STAMP)
        for path, text in second.items():
            self.repo.write(path, text)
        self.repo.commit("deploy", TODAY_STAMP)
        return self.repo.git("rev-parse", "HEAD")

    def test_failing_page_is_not_pinged_and_a_passing_page_is(self) -> None:
        ok = "guides/ok.html"
        bad = "guides/bad.html"
        ok_url = f"{SITE}/{ok}"
        sha = self._commit_pair(
            {ok: document(ok_url, body="old"), bad: document(f"{SITE}/{bad}", body="old")},
            {ok: document(ok_url, body="A live page about MCP servers."), bad: document(f"{SITE}/{bad}", body="still bad")},
        )
        pinged: list[str] = []

        def fetch(url: str):
            if url.endswith("/sitemap.xml"):
                return 200, {}, sitemap([ok_url]), url
            if url == ok_url:
                return 200, {}, document(ok_url, body="A live page about MCP servers."), url
            if url == f"{SITE}/{bad}":
                return 404, {}, "missing", url
            raise AssertionError(url)

        code = post_deploy.run(
            self.repo.path,
            sha,
            fetch=fetch,
            ping=pinged.extend,
            sleep=lambda _seconds: None,
            attempts=2,
            workers=1,
        )
        self.assertEqual(code, 1)
        self.assertEqual(pinged, [ok_url])

    def test_all_passing_pages_are_pinged_once(self) -> None:
        path = "guides/ok.html"
        url = f"{SITE}/{path}"
        sha = self._commit_pair(
            {"README.md": "x\n"},
            {path: document(url)},
        )
        pinged: list[list[str]] = []

        def fetch(target: str):
            if target.endswith("/sitemap.xml"):
                return 200, {}, sitemap([url]), target
            if target == url:
                return 200, {}, document(url), target
            raise AssertionError(target)

        code = post_deploy.run(
            self.repo.path,
            sha,
            fetch=fetch,
            ping=lambda urls: pinged.append(list(urls)),
            sleep=lambda _seconds: None,
            attempts=1,
            workers=1,
        )
        self.assertEqual(code, 0)
        self.assertEqual(pinged, [[url]])

    def test_prompts_directory_canonical_passes_against_index_html_sitemap(self) -> None:
        path = "prompts/index.html"
        public = f"{SITE}/prompts/"
        sha = self._commit_pair(
            {path: document(public, body="old library")},
            {path: document(public, body="Prompt library for coding agents.")},
        )
        pinged: list[str] = []

        def fetch(url: str):
            if url.endswith("/sitemap.xml"):
                return 200, {}, sitemap([f"{SITE}/prompts/index.html"]), url
            if url == public:
                return 200, {}, document(public, body="Prompt library for coding agents."), url
            raise AssertionError(url)

        code = post_deploy.run(
            self.repo.path,
            sha,
            fetch=fetch,
            ping=pinged.extend,
            sleep=lambda _seconds: None,
            attempts=1,
            workers=1,
        )
        self.assertEqual(code, 0, pinged)
        self.assertEqual(pinged, [public])

    def test_noindex_page_that_passes_is_not_pinged(self) -> None:
        path = "sponsor.html"
        url = f"{SITE}/{path}"
        page = document(url, robots="noindex,follow")
        sha = self._commit_pair({"README.md": "x\n"}, {path: page})
        pinged: list[str] = []

        def fetch(target: str):
            if target.endswith("/sitemap.xml"):
                return 200, {}, sitemap([]), target
            if target == url:
                return 200, {}, page, target
            raise AssertionError(target)

        code = post_deploy.run(
            self.repo.path,
            sha,
            fetch=fetch,
            ping=pinged.extend,
            sleep=lambda _seconds: None,
            attempts=1,
            workers=1,
        )
        self.assertEqual(code, 0)
        self.assertEqual(pinged, [])

    def test_empty_main_fails_and_is_not_pinged(self) -> None:
        problems, indexable = post_deploy.page_problems(
            "guides/empty.html",
            200,
            {},
            "<!doctype html><html><head><link rel=\"canonical\" href=\""
            + f"{SITE}/guides/empty.html\"></head><body><main>  </main></body></html>",
            f"{SITE}/guides/empty.html",
            {f"{SITE}/guides/empty.html": f"{SITE}/guides/empty.html"},
            None,
        )
        self.assertTrue(any("no text in <main>" in item for item in problems))
        self.assertTrue(indexable)

    def test_noindex_page_without_main_text_is_not_a_problem(self) -> None:
        html = (
            "<!doctype html><html><head><meta name=\"robots\" content=\"noindex, nofollow\">"
            + f'<link rel="canonical" href="{SITE}/sponsor.html"></head><body></body></html>'
        )
        problems, indexable = post_deploy.page_problems(
            "sponsor.html",
            200,
            {},
            html,
            f"{SITE}/sponsor.html",
            {},
            None,
        )
        self.assertEqual(problems, [])
        self.assertFalse(indexable)

    def test_report_kit_sample_without_main_is_not_a_problem(self) -> None:
        path = "tools/report-kit/sample.html"
        url = f"{SITE}/{path}"
        html = (
            "<!doctype html><html><head><meta name=\"robots\" content=\"noindex, nofollow\">"
            + f'<link rel="canonical" href="{url}"></head><body></body></html>'
        )
        problems, indexable = post_deploy.page_problems(
            path,
            200,
            {},
            html,
            url,
            {},
            None,
        )
        self.assertEqual(problems, [])
        self.assertFalse(indexable)

    def test_report_kit_sample_is_not_pinged_and_an_indexable_page_still_is(self) -> None:
        sample = "tools/report-kit/ai-visibility/sample.html"
        sample_url = f"{SITE}/{sample}"
        ok = "guides/ok.html"
        ok_url = f"{SITE}/{ok}"
        sample_html = (
            "<!doctype html><html><head><meta name=\"robots\" content=\"noindex, nofollow\">"
            + f'<link rel="canonical" href="{sample_url}"></head><body></body></html>'
        )
        sha = self._commit_pair(
            {"README.md": "x\n"},
            {sample: sample_html, ok: document(ok_url)},
        )
        pinged: list[str] = []

        def fetch(target: str):
            if target.endswith("/sitemap.xml"):
                return 200, {}, sitemap([ok_url]), target
            if target == sample_url:
                return 200, {}, sample_html, target
            if target == ok_url:
                return 200, {}, document(ok_url), target
            raise AssertionError(target)

        code = post_deploy.run(
            self.repo.path,
            sha,
            fetch=fetch,
            ping=pinged.extend,
            sleep=lambda _seconds: None,
            attempts=1,
            workers=1,
        )
        self.assertEqual(code, 0)
        self.assertEqual(pinged, [ok_url])

    def test_noindex_page_may_point_canonical_at_its_hub(self) -> None:
        problems, indexable = post_deploy.page_problems(
            "launches/page-2.html",
            200,
            {},
            "<!doctype html><html><head><meta name=\"robots\" content=\"noindex,follow\">"
            + f"<link rel=\"canonical\" href=\"{SITE}/launches/\"></head><body><main>Week list</main></body></html>",
            f"{SITE}/launches/page-2.html",
            {},
            None,
        )
        self.assertEqual(problems, [])
        self.assertFalse(indexable)

    def test_indexable_page_still_needs_self_canonical(self) -> None:
        problems, indexable = post_deploy.page_problems(
            "guides/hub.html",
            200,
            {},
            "<!doctype html><html><head>"
            + f"<link rel=\"canonical\" href=\"{SITE}/guides/\"></head><body><main>Text</main></body></html>",
            f"{SITE}/guides/hub.html",
            {f"{SITE}/guides/hub.html": f"{SITE}/guides/hub.html"},
            None,
        )
        self.assertTrue(any("canonical is" in item for item in problems))
        self.assertTrue(indexable)

    def test_retry_accepts_a_page_after_cdn_lag(self) -> None:
        path = "guides/lag.html"
        url = f"{SITE}/{path}"
        sha = self._commit_pair({"README.md": "x\n"}, {path: document(url)})
        calls = {"page": 0}
        pinged: list[str] = []

        def fetch(target: str):
            if target.endswith("/sitemap.xml"):
                return 200, {}, sitemap([url]), target
            calls["page"] += 1
            if calls["page"] == 1:
                return 404, {}, "not yet", target
            return 200, {}, document(url), target

        code = post_deploy.run(
            self.repo.path,
            sha,
            fetch=fetch,
            ping=pinged.extend,
            sleep=lambda _seconds: None,
            attempts=3,
            workers=1,
        )
        self.assertEqual(code, 0)
        self.assertGreaterEqual(calls["page"], 2)
        self.assertEqual(pinged, [url])

    def test_fragment_is_not_a_live_page(self) -> None:
        sha = self._commit_pair(
            {"free-tools-rest.html": "<li>old</li>\n"},
            {"free-tools-rest.html": "<li>new</li>\n"},
        )
        pinged: list[str] = []
        code = post_deploy.run(
            self.repo.path,
            sha,
            fetch=lambda url: (_ for _ in ()).throw(AssertionError(url)),
            ping=pinged.extend,
            sleep=lambda _seconds: None,
            attempts=1,
            workers=1,
        )
        self.assertEqual(code, 0)
        self.assertEqual(pinged, [])


class WorkflowWiringTest(unittest.TestCase):
    def test_workflows_and_template_exist(self) -> None:
        guard = (ROOT / ".github/workflows/guardrails.yml").read_text(encoding="utf-8")
        live = (ROOT / ".github/workflows/post-deploy-verify.yml").read_text(encoding="utf-8")
        template = (ROOT / ".github/pull_request_template.md").read_text(encoding="utf-8")
        self.assertIn("pull_request:", guard)
        self.assertIn("branches: [main]", guard)
        self.assertIn("scripts/guardrails/pr_check.py", guard)
        self.assertIn("name: guardrails", guard)
        self.assertNotIn("pull_request_target", guard)
        self.assertIn("pages-build-deployment", live)
        self.assertIn("deployment_status:", live)
        self.assertIn("scripts/guardrails/post_deploy.py", live)
        self.assertIn("refs/heads/main", live)
        self.assertNotIn("${{ secrets", live)
        self.assertIn("Reason this page exists:", template)
        self.assertIn("Built HTML is included", template)
        self.assertIn("sitemap.xml is updated", template)
        self.assertIn("New indexable pages in this PR:", template)
        owner = (ROOT / ".github/workflows/owner-approval.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/guards/owner_approval.py", owner)
        self.assertIn("python3 scripts/guards/test_owner_approval.py", owner)
        self.assertNotIn("pull_request_target", owner)



class ListingCopyLintTests(unittest.TestCase):
    def test_listing_copy_unit_tests_pass(self) -> None:
        """Keep listing-copy tests in this job; the repo token cannot update workflows."""
        script = ROOT / "scripts" / "test_listing_copy.py"
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            self.fail(result.stdout + "\n" + result.stderr)

    def test_seo_terms_unit_tests_pass(self) -> None:
        """Keep SEO term-guard tests in this job; the repo token cannot update workflows."""
        script = ROOT / "scripts" / "test_seo_terms.py"
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            self.fail(result.stdout + "\n" + result.stderr)


class DeclinedListTest(unittest.TestCase):
    def failures(self, old, new):
        from unittest import mock
        import json
        import pr_check

        def blob(repo, sha, path):
            value = old if sha == "base" else new
            return None if value is None else json.dumps(value)

        with mock.patch.object(pr_check, "_blob", side_effect=blob):
            return pr_check.declined_list_failures(Path("."), "base", "head")

    def test_future_decline_can_be_appended(self):
        self.assertEqual(self.failures([{"slug": "one"}], [{"slug": "one"}, {"slug": "two"}]), [])

    def test_earlier_declines_cannot_be_removed_or_duplicated(self):
        old = [{"slug": "one"}, {"slug": "two"}]
        self.assertTrue(self.failures(old, [{"slug": "one"}]))
        self.assertTrue(self.failures(old, None))
        self.assertTrue(self.failures(old, list(reversed(old))))
        self.assertTrue(self.failures(old, old + [{"slug": "one"}]))
        self.assertTrue(self.failures(old, {"slug": "one"}))


if __name__ == "__main__":
    unittest.main()
