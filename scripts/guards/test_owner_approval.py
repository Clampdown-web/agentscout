#!/usr/bin/env python3
"""Actor check for the owner-approved label. API responses are mocked."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import owner_approval  # noqa: E402

TOKEN = "test-token-not-a-secret"
REPO = "acme/agentscout"
LABELED = {
    "id": 10,
    "event": "labeled",
    "created_at": "2026-12-09T18:00:00Z",
    "actor": {"login": "Clampdown-web", "type": "User"},
    "label": {"name": "owner-approved"},
}


def _event(ident: int, when: str, login: str, action: str = "labeled", kind: str = "User", label: str = "owner-approved") -> dict:
    return {
        "id": ident,
        "event": action,
        "created_at": when,
        "actor": {"login": login, "type": kind},
        "label": {"name": label},
    }


class GuardPathTests(unittest.TestCase):
    def test_listed_guard_files_match_and_ordinary_pages_do_not(self):
        guards = [
            "scripts/morning_audit.py",
            "scripts/test_morning_audit.py",
            "data/frozen_nav_snapshots.json",
            "scripts/check_declined.py",
            "scripts/test_check_declined.py",
            "scripts/publish_gate.py",
            "scripts/test_publish_gate.py",
            ".github/workflows/owner-approval.yml",
            "scripts/guardrails/pr_check.py",
            "scripts/guards/owner_approval.py",
        ]
        ordinary = [
            "index.html",
            "sponsor.html",
            "scripts/fast_track_publish.py",
            "scripts/test_fast_track_publish.py",
            "data/listing_rules.json",
            "scripts/guards",
            "scripts/guardrails_notes.py",
        ]
        self.assertEqual(owner_approval.guard_files(guards + ordinary), guards)
        self.assertEqual(
            owner_approval.guard_files(["./.github/workflows/gitleaks.yml"]),
            [".github/workflows/gitleaks.yml"],
        )

    def test_rename_status_keeps_both_paths(self):
        text = "\n".join([
            "M\tscripts/morning_audit.py",
            "A\t.github/workflows/owner-approval.yml",
            "R100\tscripts/publish_gate.py\tscripts/publish_gate_moved.py",
            "D\tscripts/check_declined.py",
            "M\tindex.html",
        ])
        paths = owner_approval.parse_name_status(text)
        self.assertEqual(
            owner_approval.guard_files(paths),
            [
                "scripts/morning_audit.py",
                ".github/workflows/owner-approval.yml",
                "scripts/publish_gate.py",
                "scripts/check_declined.py",
            ],
        )


class DecisionTests(unittest.TestCase):
    def test_owner_label_still_on_the_pull_request_passes(self):
        self.assertIsNone(owner_approval.approval_problem(
            [{"name": "owner-approved"}],
            [_event(1, "2026-12-09T17:00:00Z", "someone"), LABELED],
        ))

    def test_missing_label_fails(self):
        problem = owner_approval.approval_problem([], [LABELED])
        self.assertIn("does not have the owner-approved label", problem)
        self.assertIn("Clampdown-web", problem)

    def test_label_added_by_someone_else_fails(self):
        problem = owner_approval.approval_problem(
            [{"name": "owner-approved"}],
            [_event(3, "2026-12-09T19:00:00Z", "cursoragent")],
        )
        self.assertIn("added by cursoragent, not Clampdown-web", problem)

    def test_a_later_relabel_by_someone_else_fails(self):
        events = [
            LABELED,
            _event(11, "2026-12-09T19:00:00Z", "Clampdown-web", action="unlabeled"),
            _event(12, "2026-12-09T20:00:00Z", "helper"),
        ]
        problem = owner_approval.approval_problem([{"name": "owner-approved"}], events)
        self.assertIn("added by helper, not Clampdown-web", problem)

    def test_owner_relabel_after_someone_else_passes(self):
        events = [
            _event(1, "2026-12-09T17:00:00Z", "helper"),
            _event(2, "2026-12-09T18:00:00Z", "helper", action="unlabeled"),
            LABELED,
        ]
        self.assertIsNone(owner_approval.approval_problem([{"name": "owner-approved"}], events))

    def test_a_bot_actor_fails_even_with_the_owner_login(self):
        problem = owner_approval.approval_problem(
            ["owner-approved"],
            [_event(4, "2026-12-09T18:00:00Z", "Clampdown-web", kind="Bot")],
        )
        self.assertIn("not Clampdown-web", problem)

    def test_label_present_without_a_labeled_event_fails(self):
        problem = owner_approval.approval_problem(
            [{"name": "owner-approved"}],
            [_event(5, "2026-12-09T18:00:00Z", "Clampdown-web", action="unlabeled")],
        )
        self.assertIn("do not show Clampdown-web adding it", problem)

    def test_a_different_label_does_not_count(self):
        events = [_event(6, "2026-12-09T18:00:00Z", "Clampdown-web", label="ready")]
        problem = owner_approval.approval_problem([{"name": "owner-approved"}], events)
        self.assertIn("do not show Clampdown-web adding it", problem)


class ApiTests(unittest.TestCase):
    def test_ordinary_files_do_not_call_the_api(self):
        def fetch(url, token):
            raise AssertionError(url)

        code, message = owner_approval.judge(["index.html", "sponsor.html"], REPO, "7", TOKEN, fetch)
        self.assertEqual(code, 0)
        self.assertIn("no guard files changed", message)
        self.assertNotIn(TOKEN, message)

    def test_missing_token_fails_before_the_api(self):
        def fetch(url, token):
            raise AssertionError(url)

        code, message = owner_approval.judge(["scripts/morning_audit.py"], REPO, "7", "", fetch)
        self.assertEqual(code, 1)
        self.assertIn("GITHUB_TOKEN is missing", message)
        self.assertIn("scripts/morning_audit.py", message)

    def _routes(self, events_pages: list[tuple[list, str]]) -> callable:
        calls = {"events": 0}

        def fetch(url, token):
            self.assertEqual(token, TOKEN)
            self.assertNotIn(TOKEN, url)
            self.assertTrue(url.startswith("https://api.github.com/repos/acme/agentscout/issues/7/"))
            if "/labels?" in url:
                return 200, json.dumps([{"name": "owner-approved"}]), ""
            if "/events?" in url:
                page = calls["events"]
                calls["events"] += 1
                body, link = events_pages[page]
                return 200, json.dumps(body), link
            raise AssertionError(url)

        return fetch

    def test_paginated_events_use_the_newest_owner_label(self):
        older = [_event(1, "2026-12-09T17:00:00Z", "helper")]
        link = '<https://api.github.com/repos/acme/agentscout/issues/7/events?per_page=100&page=2>; rel="next"'
        fetch = self._routes([(older, link), ([LABELED], "")])
        code, message = owner_approval.judge(["data/frozen_nav_snapshots.json"], REPO, "7", TOKEN, fetch)
        self.assertEqual(code, 0, message)
        self.assertIn("owner-approved was added by Clampdown-web", message)
        self.assertNotIn(TOKEN, message)

    def test_http_error_fails_and_does_not_echo_the_body_or_token(self):
        def fetch(url, token):
            return 403, json.dumps({"message": TOKEN}), ""

        code, message = owner_approval.judge(["scripts/publish_gate.py"], REPO, "7", TOKEN, fetch)
        self.assertEqual(code, 1)
        self.assertIn("HTTP 403", message)
        self.assertNotIn(TOKEN, message)

    def test_invalid_json_fails(self):
        def fetch(url, token):
            return 200, "not-json", ""

        code, message = owner_approval.judge(["scripts/test_publish_gate.py"], REPO, "7", TOKEN, fetch)
        self.assertEqual(code, 1)
        self.assertIn("invalid JSON", message)

    def test_next_link_without_a_page_fails_closed(self):
        def fetch(url, token):
            if "/labels?" in url:
                return 200, "[]", '<https://api.github.com/repos/acme/agentscout/issues/7/labels?per_page=100>; rel="next"'
            return 200, "[]", ""

        code, message = owner_approval.judge(["scripts/guards/owner_approval.py"], REPO, "7", TOKEN, fetch)
        self.assertEqual(code, 1)
        self.assertIn("no page number", message)

    def test_urllib_fetch_sends_a_bearer_token_and_drops_error_bodies(self):
        seen = {}

        class Response:
            status = 200
            headers = {"Link": ""}

            def read(self):
                return b"[]"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def urlopen(request, timeout=30):
            seen["url"] = request.full_url
            seen["auth"] = request.get_header("Authorization")
            seen["timeout"] = timeout
            return Response()

        original = urllib.request.urlopen
        urllib.request.urlopen = urlopen
        try:
            status, body, _link = owner_approval.urllib_fetch(
                "https://api.github.com/repos/acme/agentscout/issues/7/labels?per_page=100&page=1",
                TOKEN,
            )
        finally:
            urllib.request.urlopen = original
        self.assertEqual(status, 200)
        self.assertEqual(body, "[]")
        self.assertEqual(seen["auth"], f"Bearer {TOKEN}")
        self.assertNotIn(TOKEN, seen["url"])

        def denied(request, timeout=30):
            raise urllib.error.HTTPError(request.full_url, 401, "no", hdrs := _headers(), _body())

        urllib.request.urlopen = denied
        try:
            status, body, _link = owner_approval.urllib_fetch(
                "https://api.github.com/repos/acme/agentscout/issues/7/events?per_page=100&page=1",
                TOKEN,
            )
        finally:
            urllib.request.urlopen = original
        self.assertEqual((status, body), (401, ""))

    def test_git_diff_flags_a_renamed_guard_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = os.environ.copy()
            env.update({
                "GIT_AUTHOR_NAME": "Test",
                "GIT_AUTHOR_EMAIL": "test@example.com",
                "GIT_COMMITTER_NAME": "Test",
                "GIT_COMMITTER_EMAIL": "test@example.com",
            })

            def git(*args: str) -> str:
                proc = subprocess.run(
                    ["git", "-C", str(root), *args],
                    check=True,
                    capture_output=True,
                    text=True,
                    env=env,
                )
                return proc.stdout.strip()

            git("init", "-b", "main")
            gate = root / "scripts" / "publish_gate.py"
            gate.parent.mkdir(parents=True)
            gate.write_text("gate\n", encoding="utf-8")
            git("add", "-A")
            git("commit", "-m", "base")
            base = git("rev-parse", "HEAD")
            moved = root / "scripts" / "publish_gate_moved.py"
            gate.rename(moved)
            moved.write_text("gate changed\n", encoding="utf-8")
            git("add", "-A")
            git("commit", "-m", "head")
            head = git("rev-parse", "HEAD")
            paths = owner_approval.changed_paths(root, base, head)
        self.assertIn("scripts/publish_gate.py", owner_approval.guard_files(paths))


DECLINE_BASE = """import unittest


class CheckDeclinedTest(unittest.TestCase):
    def test_other(self):
        self.assertEqual(1, 1)

    def test_seed_lists_the_declines(self):
        rows = []
        self.assertEqual(
            [row["slug"] for row in rows],
            ["affine", "onehop"],
        )
        self.assertTrue(rows)
"""


class DeclineAppendOnlyTests(unittest.TestCase):
    def _judge(self, head, paths=None):
        def fetch(url, token):
            raise AssertionError(url)

        return owner_approval.judge(
            paths or ["scripts/test_check_declined.py", "data/declined_tools.json"],
            REPO, "7", "", fetch,
            owner_approval.append_only_decline_slugs(DECLINE_BASE, head),
        )

    def test_append_only_slug_addition_passes_without_the_label(self):
        head = DECLINE_BASE.replace('"affine", "onehop"', '"affine", "onehop", "newslug"')
        self.assertTrue(owner_approval.append_only_decline_slugs(DECLINE_BASE, head))
        code, message = self._judge(head)
        self.assertEqual(code, 0, message)
        self.assertIn("append-only decline slug", message)

    def test_removing_or_altering_a_slug_still_fails(self):
        for head in (
            DECLINE_BASE.replace('"affine", "onehop"', '"affine"'),
            DECLINE_BASE.replace('"onehop"', '"onehop-renamed"'),
            DECLINE_BASE.replace('"affine", "onehop"', '"affine", "newslug", "onehop"'),
        ):
            self.assertFalse(owner_approval.append_only_decline_slugs(DECLINE_BASE, head))
            code, _message = self._judge(head)
            self.assertEqual(code, 1)

    def test_editing_logic_or_another_function_still_fails(self):
        appended = DECLINE_BASE.replace('"affine", "onehop"', '"affine", "onehop", "newslug"')
        for head in (
            appended.replace("self.assertTrue(rows)", "self.assertTrue(True)"),
            appended.replace("self.assertEqual(1, 1)", "self.assertEqual(1, 2)"),
            appended.replace("import unittest", "import unittest\nimport os"),
        ):
            self.assertFalse(owner_approval.append_only_decline_slugs(DECLINE_BASE, head))
            code, _message = self._judge(head)
            self.assertEqual(code, 1)

    def test_append_only_addition_plus_another_guard_file_still_fails(self):
        head = DECLINE_BASE.replace('"affine", "onehop"', '"affine", "onehop", "newslug"')
        self.assertTrue(owner_approval.append_only_decline_slugs(DECLINE_BASE, head))
        code, message = self._judge(
            head,
            ["scripts/test_check_declined.py", "scripts/guards/owner_approval.py"],
        )
        self.assertEqual(code, 1)
        self.assertIn("scripts/guards/owner_approval.py", message)


class WorkflowTests(unittest.TestCase):
    def test_workflow_triggers_on_the_label_events_and_stays_read_only(self):
        text = (ROOT / ".github" / "workflows" / "owner-approval.yml").read_text(encoding="utf-8")
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        self.assertIn("types: [opened, synchronize, labeled, unlabeled]", text)
        self.assertIn("branches: [main]", text)
        self.assertNotIn("pull_request_target", code)
        self.assertNotIn("secrets.", code)
        self.assertIn("GITHUB_TOKEN: ${{ github.token }}", text)
        self.assertIn("scripts/guards/test_owner_approval.py", text)
        self.assertIn("scripts/guards/owner_approval.py", text)
        self.assertIn("issues: read", text)
        self.assertNotIn("contents: write", text)
        self.assertRegex(
            text,
            r"uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7\.0\.1",
        )
        self.assertIn("persist-credentials: false", text)


def _headers():
    from email.message import Message
    return Message()


def _body():
    import io
    return io.BytesIO(b'{"message":"nope"}')


if __name__ == "__main__":
    unittest.main()
