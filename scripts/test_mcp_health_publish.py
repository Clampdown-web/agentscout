#!/usr/bin/env python3
"""The daily handshake publish path: restamp, fresh main, one open pull request."""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "guardrails"))

import mcp_health_pages as pages_job  # noqa: E402
import mcp_health_publish as publish  # noqa: E402
import mcp_response_rate as mrr  # noqa: E402


SERVERS = {
    "one": {
        "disposition": "remote",
        "display": "rate",
        "ok_30d": 3,
        "n_30d": 3,
        "rate_30d": 1,
        "probes": 3,
    }
}


class RestampTests(unittest.TestCase):
    def test_badge_responds_and_handshake_follow_the_summary(self):
        text = (
            '<link rel="canonical" href="https://agentscouthq.com/tools/one.html">'
            '<span class="b" data-mcp-health="1">Not yet checked</span>'
            '<a class="card tile" data-s="one" data-resp="0" href="../tools/one.html"></a>'
            "<p>Handshake check: 1 of 2 remote servers checked so far. "
            "This is the initialize + tools/list probe, updated daily around 7:15 AM Pacific, "
            "separate from the link check around 7 AM PT.</p>"
        )
        updated, missed = pages_job.rewrite_document(
            text,
            servers=SERVERS,
            default_slug="one",
            sentence="Handshake check: 2 of 2 remote servers checked.",
            home_html="",
            check_html=None,
        )
        self.assertEqual(missed, [])
        self.assertIn(mrr.badge_html_for("one", SERVERS), updated)
        self.assertIn(mrr.responds_attrs("one", SERVERS), updated)
        self.assertIn("Handshake check: 2 of 2 remote servers checked.", updated)
        self.assertNotIn("Not yet checked", updated)
        self.assertNotIn('data-resp="0"', updated)

    def test_escaped_json_cards_keep_their_quotes(self):
        raw = (
            r'<a class=\"card tile\" data-s=\"one\" data-resp=\"0\" href=\"../tools/one.html\">'
            r'<span class=\"b\" data-mcp-health=\"1\">Not yet checked</span></a>'
        )
        updated, missed = pages_job.rewrite_document(raw, servers=SERVERS, default_slug=None)
        self.assertEqual(missed, [])
        self.assertIn(r'data-resp=\"1\"', updated)
        self.assertIn(r'data-rr=\"1.000\"', updated)
        self.assertIn("Responded 3/3 checks in last 30 days", updated)
        self.assertNotIn('data-resp="1"', updated)

    def test_new_sitemap_url_is_reported(self):
        before = "<urlset><url><loc>https://agentscouthq.com/tools/one.html</loc></url></urlset>"
        after = before.replace(
            "</urlset>",
            "<url><loc>https://agentscouthq.com/tools/two.html</loc></url></urlset>",
        )
        added = pages_job.new_sitemap_urls(ROOT, before, after)
        self.assertEqual(added, ["https://agentscouthq.com/tools/two.html"])
        self.assertEqual(pages_job.new_sitemap_urls(ROOT, before, before), [])


class PublishRuleTests(unittest.TestCase):
    def test_union_keeps_main_order_and_appends_new_rows(self):
        base = '{"slug":"a"}\n{"slug":"b"}\n'
        extra = '{"slug":"b"}\n{"slug":"c"}\n'
        self.assertEqual(publish.union_jsonl(base, extra), '{"slug":"a"}\n{"slug":"b"}\n{"slug":"c"}\n')

    def test_health_without_html_is_refused(self):
        message = publish.commit_block(["data/mcp-health/summary.json", "data/mcp-health/state.json"])
        self.assertIn("source/builder files changed", message)
        self.assertIn("data/mcp-health/summary.json", message)
        self.assertIn("no published *.html", message)

    def test_health_plus_rebuilt_html_is_allowed(self):
        paths = [
            "data/mcp-health/2026-11.jsonl",
            "data/mcp-health/summary.json",
            "data/mcp-health/state.json",
            "tools/one.html",
            "categories/mcp-servers.more.json",
            "tasks/connecting-tools-mcp.more.json",
            "tasks/writing-code.more.json",
            "llms.txt",
        ]
        self.assertIsNone(publish.commit_block(paths))
        for path in (
            "tasks/connecting-tools-mcp.more.json",
            "tasks/writing-code.more.json",
            "categories/mcp-servers.more.json",
        ):
            self.assertTrue(publish.allowed_path(path))

    def test_allow_list_stays_tight_around_task_fragments(self):
        self.assertFalse(publish.allowed_path("tasks/nested/writing-code.more.json"))
        self.assertFalse(publish.allowed_path("tasks/writing-code.json"))
        self.assertFalse(publish.allowed_path("best/mcp.more.json"))
        self.assertFalse(publish.allowed_path("categories/nested/mcp-servers.more.json"))

    def test_only_a_new_month_log_may_be_untracked(self):
        rows = [
            ("??", "data/mcp-health/2026-12.jsonl"),
            (" M", "data/mcp-health/summary.json"),
            (" M", "tools/one.html"),
            (" M", "tasks/connecting-tools-mcp.more.json"),
        ]
        self.assertTrue(publish.is_new_month_log("??", "data/mcp-health/2026-12.jsonl"))
        self.assertIsNone(publish.review_status(rows))
        self.assertFalse(publish.is_new_month_log("??", "data/mcp-health/2026-13.jsonl"))
        self.assertFalse(publish.is_new_month_log("??", "data/mcp-health/notes.txt"))
        self.assertFalse(publish.is_new_month_log("A ", "data/mcp-health/2026-12.jsonl"))
        refused = publish.review_status([("??", "tools/extra.html"), (" M", "tools/one.html")])
        self.assertIn("tools/extra.html", refused)
        self.assertIn("status other than a modification", refused)

    def test_sitemap_and_new_paths_are_refused(self):
        message = publish.commit_block(["data/mcp-health/summary.json", "tools/one.html", "sitemap.xml"])
        self.assertIn("unexpected paths", message)
        self.assertIn("sitemap.xml", message)

    def test_branch_name_stays_on_the_bot_prefix(self):
        self.assertEqual(publish.make_branch("2026-11-25", "455"), "bot/mcp-health-2026-11-25-455")
        with self.assertRaises(RuntimeError):
            publish.make_branch("2026-11-25", "main")
        with self.assertRaises(RuntimeError):
            publish.make_branch("2026-11-25", "../main")

    def test_older_bot_pull_requests_sort_oldest_first(self):
        rows = publish.select_health_prs(
            [
                {"number": 2, "headRefName": "bot/mcp-health-2026-11-24-9", "updatedAt": "2026-11-24T00:00:00Z"},
                {"number": 1, "headRefName": "feature", "updatedAt": "2026-11-25T00:00:00Z"},
                {"number": 3, "headRefName": "bot/mcp-health-2026-11-23-8", "updatedAt": "2026-11-23T00:00:00Z"},
                {
                    "number": 9,
                    "headRefName": "bot/mcp-health-2026-11-22-1",
                    "updatedAt": "2026-11-22T00:00:00Z",
                    "isCrossRepository": True,
                },
            ]
        )
        self.assertEqual([row["number"] for row in rows], [3, 2])

    def test_carried_state_is_kept_only_when_rows_are_new(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        health = tmp / "data" / "mcp-health"
        health.mkdir(parents=True)
        (health / "2026-11.jsonl").write_text('{"slug":"a"}\n', encoding="utf-8")
        (health / "state.json").write_text('{"next_slug":"main"}\n', encoding="utf-8")
        already = {"2026-11.jsonl": '{"slug":"a"}\n', "state.json": '{"next_slug":"old"}\n'}
        self.assertFalse(publish.overlay_carried(tmp, already))
        self.assertEqual(json.loads((health / "state.json").read_text(encoding="utf-8"))["next_slug"], "main")
        fresh = {"2026-11.jsonl": '{"slug":"b"}\n', "state.json": '{"next_slug":"next"}\n'}
        self.assertTrue(publish.overlay_carried(tmp, fresh))
        self.assertIn('"slug":"b"', (health / "2026-11.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((health / "state.json").read_text(encoding="utf-8"))["next_slug"], "next")

    def test_merge_keeps_probe_state_and_main_rows(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        health = tmp / "data" / "mcp-health"
        health.mkdir(parents=True)
        (health / "2026-11.jsonl").write_text('{"slug":"main-only","ts":"2026-11-25T00:00:00Z"}\n', encoding="utf-8")
        probe_summary = {
            "generated": "2026-11-25T01:00:00-08:00",
            "min_probes": 3,
            "registry_complete": False,
            "servers": {
                "probed": {"disposition": "remote", "display": "insufficient", "probes": 1},
            },
        }
        probe = {
            "2026-11.jsonl": '{"slug":"probed","ts":"2026-11-25T01:00:00Z","outcome":"responded"}\n',
            "state.json": '{"deferred":["later"],"next_slug":"probed","updated":"2026-11-25T01:00:00-08:00"}\n',
            "summary.json": json.dumps(probe_summary),
        }
        publish.merge_probe_health(tmp, probe)
        lines = (health / "2026-11.jsonl").read_text(encoding="utf-8")
        self.assertIn('"slug":"main-only"', lines)
        self.assertIn('"slug":"probed"', lines)
        state = json.loads((health / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["next_slug"], "probed")
        self.assertEqual(state["deferred"], ["later"])
        summary = json.loads((health / "summary.json").read_text(encoding="utf-8"))
        self.assertIn("probed", summary["servers"])
        self.assertIn("main-only", summary["servers"])


class RebuildFixtureTests(unittest.TestCase):
    def test_fixture_restamp_does_not_add_a_sitemap_url(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        health = tmp / "data" / "mcp-health"
        health.mkdir(parents=True)
        (health / "summary.json").write_text(
            json.dumps({"servers": SERVERS}) + "\n",
            encoding="utf-8",
        )
        (health / "2026-11.jsonl").write_text(
            '{"slug":"one","ts":"2026-11-25T00:00:00Z","outcome":"responded","transport":"streamable-http",'
            '"latency_ms":10,"protocol_version":"2025-06-18","tool_count":1}\n',
            encoding="utf-8",
        )
        page = tmp / "tools" / "one.html"
        page.parent.mkdir()
        page.write_text(
            '<link rel="canonical" href="https://agentscouthq.com/tools/one.html">'
            '<span class="b" data-mcp-health="1">Not yet checked</span>'
            '<section id="reviews"></section>',
            encoding="utf-8",
        )
        sitemap = "<urlset><url><loc>https://agentscouthq.com/tools/one.html</loc></url></urlset>\n"
        (tmp / "sitemap.xml").write_text(sitemap, encoding="utf-8")
        report = pages_job.rebuild_pages(tmp)
        self.assertGreaterEqual(report["files"], 1)
        self.assertEqual(report["sitemap_urls_added"], 0)
        self.assertEqual((tmp / "sitemap.xml").read_text(encoding="utf-8"), sitemap)
        rebuilt = page.read_text(encoding="utf-8")
        self.assertIn("Responded 3/3 checks in last 30 days", rebuilt)
        self.assertIn('data-mcp-check="1"', rebuilt)
        self.assertNotIn("tools/two.html", rebuilt)

    def test_replacement_text_is_not_read_as_a_backreference(self):
        cadence = pages_job.CADENCE_FALLBACK
        text = "Handshake check: 1 of 2 remote servers checked so far. " + cadence
        updated, missed = pages_job.rewrite_document(
            text,
            servers=SERVERS,
            sentence=r"Handshake check: \1 stayed literal.",
            cadence=cadence,
        )
        self.assertEqual(missed, [])
        self.assertIn(r"\1 stayed literal.", updated)


class CheckWaitTests(unittest.TestCase):
    def _run(self, rows_for):
        def run(argv, **_kwargs):
            workflow = argv[argv.index("--workflow") + 1]

            class Result:
                returncode = 0
                stdout = json.dumps(rows_for(workflow))
                stderr = ""

            return Result()

        return run

    def test_auto_merge_waits_until_all_four_succeed(self):
        calls = {"n": 0}

        def rows_for(_workflow):
            calls["n"] += 1
            return [{
                "headSha": "abc",
                "status": "completed",
                "conclusion": "success",
                "createdAt": "2026-11-25T00:00:00Z",
            }]

        failed = publish.wait_for_checks(
            "owner/repo", "bot/mcp-health-2026-11-25-1", "abc",
            run=self._run(rows_for), sleep=lambda _seconds: None, clock=lambda: 0, timeout=30, poll=15,
        )
        self.assertEqual(failed, [])
        self.assertEqual(calls["n"], len(publish.CI_WORKFLOWS))

    def test_a_failed_check_blocks_auto_merge(self):
        def rows_for(workflow):
            conclusion = "failure" if workflow == "gitleaks.yml" else "success"
            return [{
                "headSha": "abc",
                "status": "completed",
                "conclusion": conclusion,
                "createdAt": "2026-11-25T00:00:00Z",
            }]

        failed = publish.wait_for_checks(
            "owner/repo", "branch", "abc",
            run=self._run(rows_for), sleep=lambda _seconds: (_ for _ in ()).throw(AssertionError("should not poll again")),
            clock=lambda: 0, timeout=30, poll=15,
        )
        self.assertEqual(failed, ["gitleaks.yml failure"])

    def test_approval_gated_pull_request_runs_are_ignored(self):
        # Nov 25-26: the pull_request runs landed at action_required seconds
        # after the PR opened and the job gave up before the dispatched runs ended.
        def rows_for(_workflow):
            return [
                {
                    "headSha": "abc",
                    "status": "completed",
                    "conclusion": "action_required",
                    "createdAt": "2026-11-27T00:06:31Z",
                },
                {
                    "headSha": "abc",
                    "status": "completed",
                    "conclusion": "success",
                    "createdAt": "2026-11-27T00:06:30Z",
                },
            ]

        failed = publish.wait_for_checks(
            "owner/repo", "branch", "abc",
            run=self._run(rows_for), sleep=lambda _seconds: None, clock=lambda: 0, timeout=30, poll=15,
        )
        self.assertEqual(failed, [])

    def test_only_approval_gated_runs_are_missing(self):
        # No dispatched run ever appears. Say so. Do not sit until the timeout.
        sleeps = {"n": 0}

        def sleep(_seconds):
            sleeps["n"] += 1

        def rows_for(_workflow):
            return [{
                "databaseId": 99,
                "event": "pull_request",
                "headSha": "abc",
                "status": "completed",
                "conclusion": "action_required",
                "createdAt": "2026-11-27T00:06:30Z",
            }]

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            failed = publish.wait_for_checks(
                "owner/repo", "branch", "abc",
                run=self._run(rows_for), sleep=sleep, clock=lambda: 0,
                timeout=35 * 60, poll=15,
            )
        self.assertEqual(
            sorted(failed),
            sorted(f"{name} missing" for name in publish.CI_WORKFLOWS),
        )
        self.assertEqual(sleeps["n"], publish.MISSING_POLLS - 1)
        self.assertIn("required checks did not succeed:", buf.getvalue())
        self.assertIn("guardrails.yml missing", buf.getvalue())

    def test_action_required_status_does_not_hide_a_dispatched_success(self):
        # 2 Dec 2026: the later pull_request run was the newest row. Its
        # status was the approval gate and its conclusion was not the string
        # the old filter required, so the older successful dispatch was ignored.
        def rows_for(_workflow):
            return [
                {
                    "databaseId": 99,
                    "event": "pull_request",
                    "headSha": "abc",
                    "status": "action_required",
                    "conclusion": None,
                    "createdAt": "2026-12-02T17:03:24Z",
                },
                {
                    "databaseId": 42,
                    "event": "workflow_dispatch",
                    "headSha": "abc",
                    "status": "completed",
                    "conclusion": "success",
                    "createdAt": "2026-12-02T16:53:40Z",
                },
            ]

        failed = publish.wait_for_checks(
            "owner/repo", "branch", "abc",
            run=self._run(rows_for),
            sleep=lambda _seconds: (_ for _ in ()).throw(AssertionError("should not poll again")),
            clock=lambda: 0, timeout=35 * 60, poll=15,
        )
        self.assertEqual(failed, [])

    def test_waiting_for_approval_does_not_hide_a_dispatched_success(self):
        def rows_for(_workflow):
            return [
                {
                    "databaseId": 99,
                    "event": "pull_request",
                    "headSha": "abc",
                    "status": "waiting",
                    "conclusion": "",
                    "createdAt": "2026-12-02T17:03:24Z",
                },
                {
                    "databaseId": 42,
                    "event": "workflow_dispatch",
                    "headSha": "abc",
                    "status": "completed",
                    "conclusion": "success",
                    "createdAt": "2026-12-02T16:53:40Z",
                },
            ]

        failed = publish.wait_for_checks(
            "owner/repo", "branch", "abc",
            run=self._run(rows_for), sleep=lambda _seconds: None, clock=lambda: 0, timeout=30, poll=15,
        )
        self.assertEqual(failed, [])

    def test_a_failed_dispatch_is_not_hidden_by_a_later_approval_run(self):
        def rows_for(workflow):
            conclusion = "failure" if workflow == "gitleaks.yml" else "success"
            return [
                {
                    "databaseId": 99,
                    "event": "pull_request",
                    "headSha": "abc",
                    "status": "action_required",
                    "conclusion": None,
                    "createdAt": "2026-12-02T17:03:24Z",
                },
                {
                    "databaseId": 42,
                    "event": "workflow_dispatch",
                    "headSha": "abc",
                    "status": "completed",
                    "conclusion": conclusion,
                    "createdAt": "2026-12-02T16:53:40Z",
                },
            ]

        failed = publish.wait_for_checks(
            "owner/repo", "branch", "abc",
            run=self._run(rows_for),
            sleep=lambda _seconds: (_ for _ in ()).throw(AssertionError("should not poll again")),
            clock=lambda: 0, timeout=35 * 60, poll=15,
        )
        self.assertEqual(failed, ["gitleaks.yml failure"])

    def test_waits_only_on_the_dispatched_run_id(self):
        calls = []

        def run(argv, **_kwargs):
            calls.append(list(argv))

            class Result:
                returncode = 0
                stdout = ""
                stderr = ""

            result = Result()
            if argv[1] == "api":
                result.stdout = json.dumps({
                    "id": 42,
                    "head_sha": "abc",
                    "event": "workflow_dispatch",
                    "status": "completed",
                    "conclusion": "success",
                    "created_at": "2026-12-02T16:53:40Z",
                })
                return result
            result.stdout = json.dumps([
                {
                    "databaseId": 99,
                    "event": "pull_request",
                    "headSha": "abc",
                    "status": "in_progress",
                    "conclusion": None,
                    "createdAt": "2026-12-02T17:03:24Z",
                },
                {
                    "databaseId": 42,
                    "event": "workflow_dispatch",
                    "headSha": "abc",
                    "status": "in_progress",
                    "conclusion": None,
                    "createdAt": "2026-12-02T16:53:40Z",
                },
            ])
            return result

        failed = publish.wait_for_checks(
            "owner/repo", "branch", "abc",
            run=run, sleep=lambda _seconds: None, clock=lambda: 0, timeout=35 * 60, poll=15,
        )
        self.assertEqual(failed, [])
        api_calls = [argv for argv in calls if argv[1] == "api"]
        self.assertEqual(len(api_calls), len(publish.CI_WORKFLOWS))
        self.assertTrue(all(argv[2].endswith("/actions/runs/42") for argv in api_calls))
        listed = [argv for argv in calls if argv[1:3] == ["run", "list"]]
        self.assertEqual(len(listed), len(publish.CI_WORKFLOWS))

    def test_gh_run_list_failure_is_logged_and_not_left_pending(self):
        calls = {"n": 0}
        slept = []

        def run(argv, **_kwargs):
            calls["n"] += 1

            class Result:
                returncode = 1
                stdout = ""
                stderr = "HTTP 502: bad gateway\n"

            return Result()

        def sleep(seconds):
            slept.append(seconds)

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            failed = publish.wait_for_checks(
                "owner/repo", "branch", "abc",
                run=run, sleep=sleep, clock=lambda: 0, timeout=35 * 60, poll=20,
            )
        log = buf.getvalue()
        self.assertIn("gh run list failed: HTTP 502: bad gateway", log)
        self.assertIn("required checks did not succeed:", log)
        self.assertEqual(calls["n"], publish.GH_ATTEMPTS * len(publish.CI_WORKFLOWS))
        self.assertEqual(slept, [publish.GH_RETRY_SECONDS] * ((publish.GH_ATTEMPTS - 1) * len(publish.CI_WORKFLOWS)))
        self.assertEqual(
            failed,
            [f"{name} gh run list failed: HTTP 502: bad gateway" for name in publish.CI_WORKFLOWS],
        )
        self.assertFalse(any("timed out" in item for item in failed))

    def test_a_gh_run_list_failure_is_retried_then_succeeds(self):
        calls = {"n": 0}

        def run(argv, **_kwargs):
            calls["n"] += 1

            class Result:
                returncode = 0
                stdout = ""
                stderr = ""

            result = Result()
            if calls["n"] == 1:
                result.returncode = 1
                result.stderr = "temporary error"
                return result
            result.stdout = json.dumps([{
                "databaseId": 42,
                "event": "workflow_dispatch",
                "headSha": "abc",
                "status": "completed",
                "conclusion": "success",
                "createdAt": "2026-12-02T16:53:40Z",
            }])
            return result

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            failed = publish.wait_for_checks(
                "owner/repo", "branch", "abc",
                run=run, sleep=lambda _seconds: None, clock=lambda: 0, timeout=35 * 60, poll=20,
            )
        self.assertEqual(failed, [])
        self.assertIn("gh run list failed: temporary error", buf.getvalue())
        self.assertEqual(calls["n"], len(publish.CI_WORKFLOWS) + 1)

    def test_gh_api_failure_is_logged(self):
        def run(argv, **_kwargs):
            class Result:
                returncode = 0
                stdout = ""
                stderr = ""

            result = Result()
            if argv[1] == "api":
                result.returncode = 1
                result.stderr = "API rate limit exceeded"
                return result
            result.stdout = json.dumps([{
                "databaseId": 42,
                "event": "workflow_dispatch",
                "headSha": "abc",
                "status": "queued",
                "conclusion": None,
                "createdAt": "2026-12-02T16:53:40Z",
            }])
            return result

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            failed = publish.wait_for_checks(
                "owner/repo", "branch", "abc",
                run=run, sleep=lambda _seconds: None, clock=lambda: 0, timeout=35 * 60, poll=20,
            )
        self.assertIn("gh api failed: API rate limit exceeded", buf.getvalue())
        self.assertEqual(
            failed,
            [f"{name} gh api failed: API rate limit exceeded" for name in publish.CI_WORKFLOWS],
        )

    def test_in_progress_dispatched_run_keeps_the_overall_timeout(self):
        now = {"t": 0}

        def sleep(seconds):
            now["t"] += seconds

        def run(argv, **_kwargs):
            class Result:
                returncode = 0
                stdout = ""
                stderr = ""

            result = Result()
            if argv[1] == "api":
                result.stdout = json.dumps({
                    "id": 7,
                    "head_sha": "abc",
                    "event": "workflow_dispatch",
                    "status": "in_progress",
                    "conclusion": None,
                    "created_at": "2026-12-02T16:53:40Z",
                })
                return result
            result.stdout = json.dumps([{
                "databaseId": 7,
                "event": "workflow_dispatch",
                "headSha": "abc",
                "status": "in_progress",
                "conclusion": None,
                "createdAt": "2026-12-02T16:53:40Z",
            }])
            return result

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            failed = publish.wait_for_checks(
                "owner/repo", "branch", "abc",
                run=run, sleep=sleep, clock=lambda: now["t"], timeout=30, poll=15,
            )
        self.assertEqual(failed, [f"{name} timed out" for name in publish.CI_WORKFLOWS])
        self.assertIn("required checks did not succeed:", buf.getvalue())
        self.assertIn("guardrails.yml timed out", buf.getvalue())

    def test_an_early_pull_request_run_is_not_pinned(self):
        # The pull_request run can be listed before workflow_dispatch is.
        # It must not become the id we wait on, or the dispatched success is hidden.
        calls = {"n": 0}
        seen = []

        def run(argv, **_kwargs):
            calls["n"] += 1
            seen.append(list(argv))

            class Result:
                returncode = 0
                stdout = ""
                stderr = ""

            result = Result()
            if calls["n"] <= len(publish.CI_WORKFLOWS):
                result.stdout = json.dumps([{
                    "databaseId": 99,
                    "event": "pull_request",
                    "headSha": "abc",
                    "status": "in_progress",
                    "conclusion": None,
                    "createdAt": "2026-12-02T16:53:30Z",
                }])
                return result
            result.stdout = json.dumps([{
                "databaseId": 42,
                "event": "workflow_dispatch",
                "headSha": "abc",
                "status": "completed",
                "conclusion": "success",
                "createdAt": "2026-12-02T16:53:40Z",
            }])
            return result

        failed = publish.wait_for_checks(
            "owner/repo", "branch", "abc",
            run=run, sleep=lambda _seconds: None, clock=lambda: 0, timeout=35 * 60, poll=15,
        )
        self.assertEqual(failed, [])
        self.assertTrue(all(argv[1] != "api" for argv in seen))
        self.assertGreater(calls["n"], len(publish.CI_WORKFLOWS))

    def test_a_real_pull_request_run_counts_when_nothing_was_dispatched(self):
        def rows_for(_workflow):
            return [{
                "databaseId": 5,
                "event": "pull_request",
                "headSha": "abc",
                "status": "completed",
                "conclusion": "success",
                "createdAt": "2026-12-02T16:53:40Z",
            }]

        failed = publish.wait_for_checks(
            "owner/repo", "branch", "abc",
            run=self._run(rows_for), sleep=lambda _seconds: None, clock=lambda: 0, timeout=30, poll=15,
        )
        self.assertEqual(failed, [])

    def test_timeout_leaves_the_unfinished_workflows(self):
        now = {"t": 0}

        def clock():
            return now["t"]

        def sleep(seconds):
            now["t"] += seconds

        def rows_for(workflow):
            if workflow == "guardrails.yml":
                return [{
                    "headSha": "abc",
                    "status": "completed",
                    "conclusion": "success",
                    "createdAt": "2026-11-25T00:00:00Z",
                }]
            return [{
                "headSha": "abc",
                "status": "in_progress",
                "conclusion": None,
                "createdAt": "2026-11-25T00:00:00Z",
            }]

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            failed = publish.wait_for_checks(
                "owner/repo", "branch", "abc",
                run=self._run(rows_for), sleep=sleep, clock=clock, timeout=30, poll=15,
            )
        self.assertIn("security.yml timed out", failed)
        self.assertIn("gitleaks.yml timed out", failed)
        self.assertIn("codeql.yml timed out", failed)
        self.assertNotIn("guardrails.yml timed out", failed)
        self.assertIn("security.yml timed out", buf.getvalue())


class OpenHealthPrTests(unittest.TestCase):
    """The carry step lists open bot/mcp-health pull requests through _gh_json.

    The 3 Dec 2026 run crashed here: a leftover 2-arg _gh_json was shadowed by
    the retry helper, so list_open_health_prs raised TypeError before any probe.
    """

    def _result(self, returncode=0, stdout="", stderr=""):
        class Result:
            pass

        result = Result()
        result.returncode = returncode
        result.stdout = stdout
        result.stderr = stderr
        return result

    def test_lists_open_bot_pull_requests(self):
        calls = []

        def run(argv, **_kwargs):
            calls.append(list(argv))
            return self._result(stdout=json.dumps([
                {
                    "number": 267,
                    "headRefName": "bot/mcp-health-2026-12-02-46927403332",
                    "updatedAt": "2026-12-02T00:00:00Z",
                },
                {
                    "number": 1,
                    "headRefName": "feature",
                    "updatedAt": "2026-12-03T00:00:00Z",
                },
            ]))

        rows = publish.list_open_health_prs(
            "Clampdown-web/agentscout", run, sleep=lambda _seconds: None,
        )
        self.assertEqual([row["number"] for row in rows], [267])
        self.assertEqual(calls[0][:4], ["gh", "pr", "list", "--repo"])
        self.assertIn("Clampdown-web/agentscout", calls[0])
        self.assertEqual(len(calls), 1)

    def test_a_failed_pr_list_is_retried_then_raises(self):
        calls = {"n": 0}
        slept = []

        def run(_argv, **_kwargs):
            calls["n"] += 1
            return self._result(returncode=1, stderr="HTTP 502: bad gateway\n")

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            with self.assertRaises(RuntimeError) as caught:
                publish.list_open_health_prs(
                    "Clampdown-web/agentscout",
                    run,
                    sleep=lambda seconds: slept.append(seconds),
                )
        self.assertIn("gh pr list failed: HTTP 502: bad gateway", str(caught.exception))
        self.assertIn("gh pr list failed: HTTP 502: bad gateway", buf.getvalue())
        self.assertEqual(calls["n"], publish.GH_ATTEMPTS)
        self.assertEqual(slept, [publish.GH_RETRY_SECONDS] * (publish.GH_ATTEMPTS - 1))

    def test_a_failed_pr_list_is_retried_then_succeeds(self):
        calls = {"n": 0}

        def run(_argv, **_kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                return self._result(returncode=1, stderr="temporary error")
            return self._result(stdout=json.dumps([{
                "number": 267,
                "headRefName": "bot/mcp-health-2026-12-02-46927403332",
                "updatedAt": "2026-12-02T00:00:00Z",
            }]))

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            rows = publish.list_open_health_prs(
                "Clampdown-web/agentscout", run, sleep=lambda _seconds: None,
            )
        self.assertEqual([row["number"] for row in rows], [267])
        self.assertIn("gh pr list failed: temporary error", buf.getvalue())
        self.assertEqual(calls["n"], 2)

    def test_unexpected_pr_list_json_is_not_treated_as_empty(self):
        def run(_argv, **_kwargs):
            return self._result(stdout='{"message":"nope"}')

        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(RuntimeError) as caught:
                publish.list_open_health_prs(
                    "Clampdown-web/agentscout",
                    run,
                    sleep=lambda _seconds: None,
                    attempts=1,
                )
        self.assertIn("unexpected gh JSON", str(caught.exception))

    def test_approves_action_required_pull_request_runs(self):
        calls = []

        def run(argv, **_kwargs):
            calls.append(list(argv))
            if argv[:3] == ["gh", "run", "list"]:
                return self._result(stdout=json.dumps([
                    {
                        "databaseId": 11,
                        "event": "pull_request",
                        "status": "completed",
                        "conclusion": "action_required",
                        "workflowName": "guardrails",
                    },
                    {
                        "databaseId": 12,
                        "event": "workflow_dispatch",
                        "status": "completed",
                        "conclusion": "success",
                        "workflowName": "guardrails",
                    },
                ]))
            return self._result(stdout="{}")

        approved = publish.approve_held_runs("owner/repo", "bot/mcp-health-day-1", run=run)
        self.assertEqual(approved, ["guardrails"])
        self.assertTrue(any(call[:4] == ["gh", "api", "-X", "POST"] and call[-1].endswith("/actions/runs/11/approve") for call in calls))
        self.assertFalse(any(call[-1].endswith("/actions/runs/12/approve") for call in calls if call and str(call[-1]).endswith("/approve")))

    def test_pr_guardrails_waits_until_the_pull_request_check_passes(self):
        seen = {"checks": 0}

        def run(argv, **_kwargs):
            if argv[:3] == ["gh", "pr", "checks"]:
                seen["checks"] += 1
                if seen["checks"] == 1:
                    return self._result(stdout="CodeQL\tpass\t3s\thttps://example.test\n")
                return self._result(stdout="guardrails\tpass\t6m\thttps://example.test\n")
            return self._result(stdout="")

        missing = publish.wait_for_pr_guardrails(
            "owner/repo", 454, run=run, sleep=lambda _s: None, clock=lambda: 0, timeout=30, poll=1,
        )
        self.assertEqual(missing, [])
        self.assertGreaterEqual(seen["checks"], 2)

    def test_pr_guardrails_accepts_a_successful_head_check_when_pr_checks_omit_it(self):
        def run(argv, **_kwargs):
            if argv[:3] == ["gh", "pr", "checks"]:
                return self._result(stdout="CodeQL\tpass\t3s\thttps://example.test\n")
            if argv[:3] == ["gh", "pr", "view"]:
                return self._result(stdout="b6fea060abe9eef3fa5f351baadc1d41643e6f2a\n")
            if argv[:2] == ["gh", "api"]:
                return self._result(stdout="success\n")
            return self._result(stdout="")

        missing = publish.wait_for_pr_guardrails(
            "owner/repo", 534, run=run, sleep=lambda _s: None, clock=lambda: 0, timeout=30, poll=1,
        )
        self.assertEqual(missing, [])

    def test_one_gh_json_helper(self):
        import inspect

        defs = [
            line.strip()
            for line in inspect.getsource(publish).splitlines()
            if line.startswith("def _gh_json(")
        ]
        self.assertEqual(defs, [
            "def _gh_json(run, argv: list[str], pause, attempts: int, retry_seconds: float, expect: str):",
        ])


if __name__ == "__main__":
    unittest.main()
