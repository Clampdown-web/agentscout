#!/usr/bin/env python3
"""Fail a pull request that edits a guard file unless the owner approved it.

Guard files are the pre-publish audit, its snapshot, the workflow files, the
guardrail and guard scripts, the declined-submission check, and the publish
gate. A pull request that does not touch one of those paths passes.

One narrow exception: a change whose only guard file is
scripts/test_check_declined.py and which strictly appends string-literal
slugs to the expected list in test_seed_lists_the_declines passes without
the label. Any other edit to that file still needs it.

A pull request that does touch one passes only when the pull request has the
label owner-approved and the issue events show that GitHub user Clampdown-web
added that label. The events come from the issue events API. The token is
GITHUB_TOKEN and is never printed.

  GITHUB_TOKEN=... GITHUB_REPOSITORY=owner/name PR_NUMBER=1 \\
    BASE_SHA=<40 hex> HEAD_SHA=<40 hex> \\
    python3 scripts/guards/owner_approval.py

Exit 0 means the pull request may proceed. Exit 1 prints the reason.
"""

from __future__ import annotations

import ast
import copy
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OWNER = "Clampdown-web"
LABEL = "owner-approved"
API = "https://api.github.com"

EXACT_GUARDS = frozenset({
    "scripts/morning_audit.py",
    "scripts/test_morning_audit.py",
    "data/frozen_nav_snapshots.json",
    "scripts/check_declined.py",
    "scripts/test_check_declined.py",
    "scripts/publish_gate.py",
    "scripts/test_publish_gate.py",
})
PREFIX_GUARDS = (
    ".github/workflows/",
    "scripts/guardrails/",
    "scripts/guards/",
)
_SHA = re.compile(r"^[0-9a-f]{40}$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_MAX_PAGES = 50
DECLINE_TEST = "scripts/test_check_declined.py"


class ApprovalError(Exception):
    """The check could not be completed. The pull request does not pass."""


def normalize(path: str) -> str:
    rel = path.replace("\\", "/")
    if rel.startswith("./"):
        return rel[2:]
    return rel


def is_guard(path: str) -> bool:
    rel = normalize(path)
    if rel in EXACT_GUARDS:
        return True
    return any(rel.startswith(prefix) for prefix in PREFIX_GUARDS)


def guard_files(paths: list[str]) -> list[str]:
    found = []
    seen = set()
    for path in paths:
        rel = normalize(path)
        if rel in seen or not is_guard(rel):
            continue
        seen.add(rel)
        found.append(rel)
    return found


def parse_name_status(text: str) -> list[str]:
    """Paths from git diff --name-status, including both sides of a rename."""
    paths = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0]
        if status[:1] in {"R", "C"} and len(parts) >= 3:
            paths.extend(parts[1:])
        elif len(parts) >= 2:
            paths.append(parts[1])
    return paths


def changed_paths(repo: Path, base: str, head: str) -> list[str]:
    if not _SHA.fullmatch(base or "") or not _SHA.fullmatch(head or ""):
        raise ApprovalError("BASE_SHA and HEAD_SHA must be 40-character commit ids")
    proc = subprocess.run(
        ["git", "-C", str(repo), "diff", "--name-status", "--find-renames", f"{base}...{head}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = [line.strip() for line in (proc.stderr or proc.stdout or "").splitlines() if line.strip()]
        tail = detail[-1] if detail else f"exit {proc.returncode}"
        raise ApprovalError(f"git diff failed ({tail})")
    return parse_name_status(proc.stdout)


def _decline_slug_list(tree: ast.Module) -> ast.List | None:
    """The expected slug list in test_seed_lists_the_declines, or None.

    It is the list compared against [row["slug"] for row in rows] in an
    assertEqual call inside that one function. Anything ambiguous (zero or
    several matches, non-string entries) returns None so the caller fails
    closed and still requires the label.
    """
    functions = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "test_seed_lists_the_declines"
    ]
    if len(functions) != 1:
        return None
    found = []
    for node in ast.walk(functions[0]):
        if not isinstance(node, ast.Call) or len(node.args) != 2 or node.keywords:
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr != "assertEqual":
            continue
        actual, expected = node.args
        if not isinstance(actual, ast.ListComp) or not isinstance(expected, ast.List):
            continue
        elt = actual.elt
        if not isinstance(elt, ast.Subscript):
            continue
        key = elt.slice
        if not isinstance(key, ast.Constant) or key.value != "slug":
            continue
        if not all(isinstance(item, ast.Constant) and isinstance(item.value, str)
                   for item in expected.elts):
            return None
        found.append(expected)
    return found[0] if len(found) == 1 else None


def append_only_decline_slugs(base_source: str, head_source: str) -> bool:
    """True only for a strict append of slug literals to the expected list.

    The two modules must be identical as ASTs once that one list is emptied,
    so any logic, assertion, import, or other-function change fails. The
    head list must keep every base slug in order and add at least one more
    at the end; removals, alterations, and mid-list insertions fail.
    """
    try:
        base_tree = ast.parse(base_source)
        head_tree = ast.parse(head_source)
    except (SyntaxError, ValueError):
        return False
    base_list = _decline_slug_list(base_tree)
    head_list = _decline_slug_list(head_tree)
    if base_list is None or head_list is None:
        return False
    base_slugs = [item.value for item in base_list.elts]
    head_slugs = [item.value for item in head_list.elts]
    if len(head_slugs) <= len(base_slugs):
        return False
    if head_slugs[:len(base_slugs)] != base_slugs:
        return False
    base_copy = copy.deepcopy(base_tree)
    head_copy = copy.deepcopy(head_tree)
    _decline_slug_list(base_copy).elts = []
    _decline_slug_list(head_copy).elts = []
    return ast.dump(base_copy) == ast.dump(head_copy)


def _file_at(repo: Path, sha: str, path: str) -> str | None:
    if not _SHA.fullmatch(sha or ""):
        return None
    proc = subprocess.run(
        ["git", "-C", str(repo), "show", f"{sha}:{path}"],
        capture_output=True, text=True, check=False,
    )
    return proc.stdout if proc.returncode == 0 else None


def decline_append_only(repo: Path, base: str, head: str, paths: list[str]) -> bool:
    """The exemption applies only when the decline test is the sole guard file."""
    if guard_files(paths) != [DECLINE_TEST]:
        return False
    base_source = _file_at(repo, base, DECLINE_TEST)
    head_source = _file_at(repo, head, DECLINE_TEST)
    if base_source is None or head_source is None:
        return False
    return append_only_decline_slugs(base_source, head_source)


def _label_names(labels: list) -> set[str]:
    names = set()
    for item in labels:
        if isinstance(item, str) and item:
            names.add(item)
        elif isinstance(item, dict) and item.get("name"):
            names.add(str(item["name"]))
    return names


def _event_label(event: dict) -> str:
    label = event.get("label")
    if isinstance(label, dict):
        return str(label.get("name") or "")
    if isinstance(label, str):
        return label
    return ""


def latest_label_event(events: list) -> dict | None:
    """The newest labeled or unlabeled event for owner-approved."""
    relevant = []
    for event in events:
        if not isinstance(event, dict):
            continue
        if event.get("event") not in {"labeled", "unlabeled"}:
            continue
        if _event_label(event) != LABEL:
            continue
        relevant.append(event)
    if not relevant:
        return None

    def key(event: dict) -> tuple[str, int]:
        created = str(event.get("created_at") or "")
        try:
            ident = int(event.get("id") or 0)
        except (TypeError, ValueError):
            ident = 0
        return created, ident

    return max(relevant, key=key)


def approval_problem(labels: list, events: list) -> str | None:
    """None when Clampdown-web added owner-approved and the label is still present."""
    if LABEL not in _label_names(labels):
        return (
            f"this pull request changes guard files and does not have the {LABEL} label "
            f"added by {OWNER}"
        )
    latest = latest_label_event(events)
    if latest is None or latest.get("event") != "labeled":
        return (
            f"the {LABEL} label is on the pull request but the issue events do not show "
            f"{OWNER} adding it"
        )
    actor = latest.get("actor") or {}
    if not isinstance(actor, dict):
        actor = {}
    login = str(actor.get("login") or "")
    kind = str(actor.get("type") or "")
    if login != OWNER or (kind and kind != "User"):
        who = login or "an unknown actor"
        if kind and kind != "User":
            who = f"{who} ({kind})"
        return f"the {LABEL} label was added by {who}, not {OWNER}"
    return None


def next_page(link: str) -> int | None:
    """Page number from a Link header's rel=next, or None when this is the last page."""
    for part in (link or "").split(","):
        if 'rel="next"' not in part:
            continue
        match = re.search(r"[?&]page=(\d+)", part)
        if not match:
            raise ApprovalError("GitHub API next link had no page number")
        return int(match.group(1))
    return None


def issue_page_url(repository: str, number: str, kind: str, page: int) -> str:
    if not _REPOSITORY.fullmatch(repository or ""):
        raise ApprovalError("GITHUB_REPOSITORY must be owner/name")
    if not str(number).isdigit() or int(number) <= 0:
        raise ApprovalError("PR_NUMBER must be a pull request number")
    if kind not in {"labels", "events"}:
        raise ApprovalError("unexpected GitHub API list")
    return f"{API}/repos/{repository}/issues/{number}/{kind}?per_page=100&page={page}"


def paged_list(repository: str, number: str, kind: str, token: str, fetch) -> list:
    """Follow issue-event pages by page number. The token is not sent anywhere else."""
    items: list = []
    page = 1
    seen: set[int] = set()
    while True:
        if page in seen or page > _MAX_PAGES:
            raise ApprovalError("GitHub API pagination did not finish")
        seen.add(page)
        url = issue_page_url(repository, number, kind, page)
        status, body, link = fetch(url, token)
        if status != 200:
            raise ApprovalError(f"GitHub API returned HTTP {status} for {kind}")
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            raise ApprovalError(f"GitHub API returned invalid JSON for {kind}") from None
        if not isinstance(data, list):
            raise ApprovalError(f"GitHub API returned an unexpected {kind} payload")
        items.extend(data)
        nxt = next_page(link)
        if nxt is None:
            return items
        if nxt <= page:
            raise ApprovalError("GitHub API pagination repeated a page")
        page = nxt


def urllib_fetch(url: str, token: str) -> tuple[int, str, str]:
    if not url.startswith(f"{API}/"):
        raise ApprovalError("refusing to send GITHUB_TOKEN to a non-GitHub URL")
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "agentscout-owner-approval",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read().decode("utf-8")
            link = response.headers.get("Link", "")
            return int(response.status), body, link
    except urllib.error.HTTPError as exc:
        exc.read()
        return int(exc.code), "", ""
    except urllib.error.URLError:
        raise ApprovalError("GitHub API could not be reached") from None


def judge(paths: list[str], repository: str, number: str, token: str, fetch,
          decline_append_only_change: bool = False) -> tuple[int, str]:
    guards = guard_files(paths)
    if not guards:
        return 0, "owner-approval: no guard files changed"
    if decline_append_only_change and guards == [DECLINE_TEST]:
        return 0, "owner-approval: append-only decline slug addition, no label needed"
    listed = "\n".join(f"  {path}" for path in guards)
    if not token:
        return 1, "owner-approval: guard files changed and GITHUB_TOKEN is missing\n" + listed
    try:
        labels = paged_list(repository, number, "labels", token, fetch)
        events = paged_list(repository, number, "events", token, fetch)
    except ApprovalError as exc:
        return 1, f"owner-approval: {exc}\n{listed}"
    problem = approval_problem(labels, events)
    if problem:
        return 1, f"owner-approval: {problem}\n{listed}"
    return 0, f"owner-approval: {LABEL} was added by {OWNER}"


def _scrub(message: str, token: str) -> str:
    if token and token in message:
        return message.replace(token, "[token]")
    return message


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "") or os.environ.get("GH_TOKEN", "")
    try:
        paths = changed_paths(REPO, os.environ.get("BASE_SHA", ""), os.environ.get("HEAD_SHA", ""))
        code, message = judge(
            paths,
            os.environ.get("GITHUB_REPOSITORY", ""),
            os.environ.get("PR_NUMBER", ""),
            token,
            urllib_fetch,
            decline_append_only(
                REPO,
                os.environ.get("BASE_SHA", ""),
                os.environ.get("HEAD_SHA", ""),
                paths,
            ),
        )
    except ApprovalError as exc:
        print(_scrub(f"owner-approval: {exc}", token))
        return 1
    print(_scrub(message, token))
    return code


if __name__ == "__main__":
    sys.exit(main())
