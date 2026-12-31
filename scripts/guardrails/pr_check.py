#!/usr/bin/env python3
"""Fail a pull request that publishes pages without the matching build output.

Reads the diff of BASE_SHA...HEAD_SHA and the pull-request body in PR_BODY.
MAIN_REF is the branch already on main (origin/main in CI). A tool page
that already exists, including one that loses noindex and joins the sitemap,
is not a new page. Owner decision, 2 Dec 2026: there is no daily cap on new
indexable pages, free or paid. The count is reported in the pull request and
does not fail this check.

Source pairing is output-aware. pages.source_outputs is the single source of
truth: HTML-generating builders and page data must land with the HTML they
write, and with sitemap.xml when indexable URLs or lastmod change. JSON, API,
metrics, Worker, and other non-HTML files do not require a page change.

It also runs scripts/lint_listing_copy.py on listing fields added or
changed in the PR (description, pricing_detail, long, features, FAQ answers),
and scripts/lint_seo_terms.py so a rewrite cannot drop product, client,
category, or protocol terms from a listing title or meta. URLs, version
strings, and the abbreviations e.g. and i.e. are not required search terms.

Exit 1 prints every failure. Exit 0 means the pull request passed.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import lint_listing_copy
import lint_seo_terms

GUARDS = SCRIPTS / "guards"
if str(GUARDS) not in sys.path:
    sys.path.insert(0, str(GUARDS))
import listing_quality_gate

from pages import (
    HEURISTIC,
    canonical_problem,
    describe_outputs,
    is_noindex,
    is_published_html,
    looks_like_document,
    normalize_url,
    output_satisfies,
    page_public_url,
    reason_problem,
    sitemap_locs,
    source_outputs,
    tools_json_metadata_only,
)

PT = ZoneInfo("America/Los_Angeles")
HISTORY_LIMIT = 400

# Proof-based source_outputs waiver (Dec 6 2026). When builder sources
# change but no generated files do, run the builders on the PR head and
# waive a group ONLY if the regenerated output is byte-identical to what is
# committed (git diff --exit-code after the build). If the build changes
# anything, or errors, or times out, the failure stands. No builder is
# waived on trust: a source with no entry here is never waived, and the
# table names the exact output paths each builder regenerates -- never a
# full-site rebuild. A full rebuild is not provable: build_site.py takes
# about 17 minutes against this job's 20-minute timeout, and its "New"
# badge flips daily as tools are added, so a fresh full build would fail
# spuriously. The narrow commands below are the only ones proven fast and
# timestamp-stable. {base} / {head} are filled in from the PR at runtime.
# Keep this table in sync with what the builders actually generate.
PROOF_COMMANDS: dict[str, tuple[list[str], list[str]]] = {
    # build_featured.py regenerates the homepage featured block and the
    # category featured blocks. run() covers the whole file, so no extra
    # confinement check is needed. It runs through run_builder.py (under
    # scripts/) so build_extras' atexit search-index hook stays off; the
    # proof regenerates only this builder's own outputs.
    "build_featured.py": (
        ["python3", "scripts/guardrails/run_builder.py", "build_featured"],
        ["index.html", "categories"],
    ),
    # build_fonts.py run() rewrites data/detail.tpl and every HTML page
    # in place (self-hosted Inter preload + CSP hosts), skipping
    # outreach-tracker.html, which it never generates. It is idempotent
    # and timestamp-stable, so re-running it on the PR head proves a
    # fonts-only change (e.g. a CodeQL URL-check fix) byte-identical, or
    # fails closed when the rebuild would change any page. The diff
    # pathspec "*.html" is recursive in git and covers every page the
    # walk can touch; detail.tpl is the one non-HTML output.
    "build_fonts.py": (
        ["python3", "scripts/guardrails/run_builder.py", "build_fonts"],
        ["*.html", "data/detail.tpl"],
    ),
    # build_site.py / build_extras.py have no narrow entry point (the full
    # build is out, see above). The badge driver re-applies ONLY the
    # Sponsored-badge insertion -- the one builder change in PR #308 -- to
    # every tool page, and refuses (exit 1) unless the PR's diff to both
    # files is confined to that badge code. Anything else fails closed.
    "build_site.py": (
        ["python3", "scripts/guardrails/proof_site.py", "{base}", "{head}"],
        ["tools"],
    ),
    "build_extras.py": (
        ["python3", "scripts/guardrails/proof_badges.py", "{base}", "{head}"],
        ["tools"],
    ),
    # scripts/pack_pages.py regenerates only the 25 bot-store/<slug>/
    # pack pages (write_pack_pages), but a clean CI checkout has no
    # role ZIPs (public copies removed in TASK-72; private staging is
    # gitignored), so the pages' ZIP inventory/fileSize would rebuild
    # as "see the ZIP after build". proof_pack_pages.py builds the 25
    # ZIPs into .bot-zips-private/roles/ first (restoring the tracked
    # pack dirs/catalog it touches), then regenerates the pages and
    # compares only their pack-owned output (title/description/
    # canonical/@graph JSON-LD/<main>) against the committed pages,
    # restoring them afterwards: a raw rewrite strips the 7 sitewide
    # post-process passes, so a full-file diff would fail all 25 pages
    # even when nothing pack-owned changed. argv[0] contains
    # "scripts/", so the build_extras atexit search-index hook stays
    # off. A fallback-only fix (TASK-73) proves pack-owned-identical,
    # while any real pack page change fails closed.
    "scripts/pack_pages.py": (
        ["python3", "scripts/guardrails/proof_pack_pages.py"],
        ["bot-store"],
    ),
    # A syntax-only build_videos.py fix must not rewrite videos/index.html.
    # The committed page carries later sitewide copy, so a raw rebuild would
    # change published text even when the guide cards are unchanged.
    "build_videos.py": (
        ["python3", "scripts/guardrails/proof_videos.py", "{base}", "{head}"],
        ["videos", "sitemap.xml"],
    ),
}
PROOF_TIMEOUT_SECONDS = 300


def attempt_proof(
    repo: Path,
    grouped: dict[tuple[str, ...], list[str]],
    base: str,
    head: str,
) -> set[tuple[str, ...]]:
    """Try to waive source_outputs groups by rebuilding and diffing.

    Returns the set of output-tuples proven byte-identical. Every other
    group keeps its failure. Prints one line per group tried, so the CI
    log shows exactly what was waived and why anything else was kept.
    """
    waived: set[tuple[str, ...]] = set()
    if not grouped:
        return waived
    status = _git(repo, "status", "--porcelain", "--untracked-files=no", check=False)
    if status.returncode != 0 or (status.stdout or "").strip():
        print("proof: skipped, working tree has uncommitted changes to tracked files (or git status failed)")
        return waived
    for outputs, sources in grouped.items():
        label = describe_outputs(outputs)
        missing = [path for path in sources if path not in PROOF_COMMANDS]
        if missing:
            print(f"proof: kept {label} - no proof command for {', '.join(missing)}")
            continue
        commands: list[list[str]] = []
        diff_paths: list[str] = []
        for path in sources:
            argv, paths = PROOF_COMMANDS[path]
            formatted = [arg.format(base=base, head=head) for arg in argv]
            if formatted not in commands:
                commands.append(formatted)
            for diff_path in paths:
                if diff_path not in diff_paths:
                    diff_paths.append(diff_path)
        failed = False
        for argv in commands:
            script = argv[1] if len(argv) >= 2 and argv[0] in ("python3", "python") else ""
            if script and not (repo / script).is_file():
                print(f"proof: kept {label} - proof script {script} not present in this checkout")
                failed = True
                break
            try:
                result = subprocess.run(
                    argv,
                    cwd=str(repo),
                    capture_output=True,
                    text=True,
                    timeout=PROOF_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired:
                print(f"proof: kept {label} - {' '.join(argv)} timed out after {PROOF_TIMEOUT_SECONDS}s")
                failed = True
                break
            except OSError as exc:
                print(f"proof: kept {label} - could not run {' '.join(argv)}: {exc}")
                failed = True
                break
            if result.returncode != 0:
                detail = (result.stderr or result.stdout or "").strip().splitlines()
                tail = detail[-1] if detail else f"exit {result.returncode}"
                print(f"proof: kept {label} - {' '.join(argv)} failed: {tail}")
                failed = True
                break
        if failed:
            continue
        diff = _git(repo, "diff", "--exit-code", "HEAD", "--", *diff_paths, check=False)
        if diff.returncode == 0:
            print(f"proof: waived {label} - regenerated output byte-identical to committed")
            waived.add(outputs)
            continue
        changed = _git(repo, "diff", "--name-only", "HEAD", "--", *diff_paths, check=False)
        names = ", ".join((changed.stdout or "").split()) or "(unknown files)"
        print(f"proof: kept {label} - rebuild changed {names}")
    return waived


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "diff.renames=false", "-C", str(repo), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _blob(repo: Path, sha: str | None, path: str) -> str | None:
    if not sha:
        return None
    result = _git(repo, "cat-file", "-p", f"{sha}:{path}", check=False)
    if result.returncode != 0:
        return None
    return result.stdout


def sitemap_document(repo: Path, sha: str | None) -> str:
    """sitemap.xml text, or the union of the section sitemaps when sitemap.xml is an index.

    Dec 10 2026 (PR #337) split sitemap.xml into section files (sitemap-tools.xml, ...);
    sitemap.xml itself now lists only the section files, so page URLs live in the children.
    """
    text = _blob(repo, sha, "sitemap.xml") or ""
    if "<sitemapindex" not in text[:2000]:
        return text
    parts = []
    for loc in re.findall(r"<sitemap>\s*<loc>([^<]+)</loc>", text):
        name = loc.strip().rsplit("/", 1)[-1]
        if name.startswith("sitemap-") and name.endswith(".xml"):
            parts.append(_blob(repo, sha, name) or "")
    return "\n".join(parts)


def _parent(repo: Path, sha: str) -> str | None:
    result = _git(repo, "rev-parse", "--verify", "--quiet", f"{sha}^", check=False)
    if result.returncode != 0:
        return None
    parent = result.stdout.strip()
    return parent or None


def _committer_date(repo: Path, sha: str) -> date:
    result = _git(repo, "show", "-s", "--format=%cI", sha)
    return datetime.fromisoformat(result.stdout.strip()).astimezone(PT).date()


def _name_status(repo: Path, base: str, head: str) -> tuple[list[tuple[str, str]], str | None]:
    result = _git(repo, "diff", "--name-status", "--no-renames", f"{base}...{head}", check=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "git diff failed").strip()
        return [], (
            f"Could not diff {base}...{head}. {detail} "
            "The checkout may not contain enough history to find the merge base."
        )
    rows: list[tuple[str, str]] = []
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or not parts[0]:
            continue
        # Renames are disabled, so a move is a delete plus an add.
        rows.append((parts[0][0], parts[-1]))
    return rows, None


def additions_today(repo: Path, main_ref: str, today: date) -> tuple[list[str], str | None]:
    """Sitemap URLs added by commits on main whose committer date is today, Pacific time.

    Returns the raw <loc> values, one per normalized URL, and an error when the
    fetched history stops before yesterday while today's commits are still going.
    """
    listed = _git(repo, "rev-list", f"--max-count={HISTORY_LIMIT + 1}", main_ref, check=False)
    if listed.returncode != 0:
        return [], f"Could not read main history at {main_ref}: {(listed.stderr or '').strip()}"
    shas = [line for line in listed.stdout.split() if line]
    truncated = len(shas) > HISTORY_LIMIT
    shas = shas[:HISTORY_LIMIT]
    added: list[str] = []
    seen: set[str] = set()
    saw_older = False
    for sha in shas:
        committed = _committer_date(repo, sha)
        if committed > today:
            continue
        if committed < today:
            saw_older = True
            break
        parent = _parent(repo, sha)
        old = sitemap_locs(sitemap_document(repo, parent))
        new = sitemap_locs(sitemap_document(repo, sha))
        for norm, raw in new.items():
            if norm in old or norm in seen:
                continue
            seen.add(norm)
            added.append(raw)
    if saw_older or not shas or _parent(repo, shas[-1]) is None:
        return added, None
    if truncated or _parent(repo, shas[-1]):
        return added, (
            f"Main history at {main_ref} does not reach a commit before {today.isoformat()} "
            "(America/Los_Angeles). The daily new-URL count would be incomplete."
        )
    return added, None


def declined_list_failures(repo: Path, base: str | None, head: str) -> list[str]:
    # Future declines may be appended alone; earlier declines must remain.
    path = "data/declined_tools.json"

    def slugs(raw: str | None) -> list[str] | None:
        if raw is None:
            return None
        try:
            rows = json.loads(raw)
        except json.JSONDecodeError:
            return None
        if not isinstance(rows, list):
            return None
        result = []
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("slug"), str) or not row["slug"].strip():
                return None
            result.append(row["slug"])
        return result

    new = slugs(_blob(repo, head, path))
    if new is None:
        return [f"{path} must be a list of declined tools, each with a slug."]
    if len(new) != len(set(new)):
        return [f"{path} contains duplicate declined tool slugs."]
    old_raw = _blob(repo, base, path)
    if old_raw is not None:
        old = slugs(old_raw)
        if old is None:
            return [f"Could not read the previous {path} to verify that earlier declines remain."]
        if new[:len(old)] != old:
            return [f"{path} removes, renames, or reorders an earlier declined tool. Append new declines at the end."]
    return []


def evaluate(repo: Path, base: str, head: str, body: str, main_ref: str, today: date) -> list[str]:
    rows, diff_error = _name_status(repo, base, head)
    if diff_error:
        return [diff_error]
    changed = [path for _status, path in rows]
    failures: list[str] = []

    # copy_source and copy_reviewed are catalog flags. They are not rendered,
    # so a tools.json edit that only sets them must not demand a rebuilt page
    # or a new sitemap lastmod.
    metadata_only_tools = False
    if "tools.json" in changed:
        merge_base = _git(repo, "merge-base", base, head, check=False)
        base_sha = merge_base.stdout.strip() if merge_base.returncode == 0 else ""
        if base_sha:
            metadata_only_tools = tools_json_metadata_only(
                _blob(repo, base_sha, "tools.json"),
                _blob(repo, head, "tools.json"),
            )

    grouped: dict[tuple[str, ...], list[str]] = {}
    for path in changed:
        if path == "tools.json" and metadata_only_tools:
            continue
        outputs = source_outputs(path)
        if outputs is None:
            continue
        if any(output_satisfies(other, outputs) for other in changed):
            continue
        grouped.setdefault(outputs, []).append(path)
    # Proof-based waiver: when builder sources change but no generated
    # files do, attempt_proof rebuilds on the PR head and waives only the
    # groups proven byte-identical. Every other group keeps its failure.
    waived = attempt_proof(repo, grouped, base, head)
    for outputs, sources in grouped.items():
        if outputs in waived:
            continue
        names = ", ".join(sources)
        noun = "file" if len(sources) == 1 else "those files"
        failures.append(
            f"{names} changed, but this pull request does not update the pages that {noun} "
            f"generate. Expected a change to one of: {describe_outputs(outputs)}. {HEURISTIC}"
        )

    merge_base = _git(repo, "merge-base", base, head, check=False)
    sitemap_base = merge_base.stdout.strip() if merge_base.returncode == 0 and merge_base.stdout.strip() else base
    old_locs = sitemap_locs(sitemap_document(repo, sitemap_base))
    head_locs = sitemap_locs(sitemap_document(repo, head))
    added_norms = set(head_locs) - set(old_locs)

    new_pages: list[tuple[str, str, bool]] = []
    for status, path in rows:
        if status != "A" or not is_published_html(path):
            continue
        document = _blob(repo, head, path)
        if document is None or not looks_like_document(document[:8000]):
            continue
        url = page_public_url(path)
        norm = normalize_url(url)
        noindex = is_noindex(document)
        listed = norm in head_locs
        new_pages.append((path, url, noindex))
        if noindex and listed:
            raw = head_locs.get(norm, url)
            failures.append(
                f"{path} is noindex, but sitemap.xml lists it ({raw}). "
                "A noindex page must stay out of the sitemap."
            )
        if (not noindex) and not listed:
            failures.append(
                f"{path} is indexable (it has no noindex) but the sitemap does not list {url}."
            )
        if (not noindex) or listed:
            problem = canonical_problem(document, path)
            if problem:
                failures.append(problem)

    indexable_paths = [path for path, _url, noindex in new_pages if not noindex]
    reason = reason_problem(body or "", indexable_paths)
    if reason:
        failures.append(reason)

    # Owner decision, 2 Dec 2026: new indexable pages are not capped. A short
    # main history still fails, because the sitemap diff would be incomplete.
    new_indexable = False
    for _path, url, noindex in new_pages:
        if noindex or normalize_url(url) not in added_norms:
            continue
        new_indexable = True
        break
    _already, history_error = additions_today(repo, main_ref, today)
    if new_indexable and history_error:
        failures.append(history_error)
    if "data/declined_tools.json" in changed:
        failures.extend(declined_list_failures(repo, sitemap_base, head))
    failures.extend(lint_listing_copy.failures(repo, base, head))
    failures.extend(lint_seo_terms.failures(repo, base, head))
    failures.extend(listing_quality_gate.blocking_messages(repo, base, head))
    return failures


def pacific_today() -> date:
    override = os.environ.get("GUARDRAIL_TODAY", "").strip()
    if override:
        return date.fromisoformat(override)
    return datetime.now(PT).date()


def main() -> int:
    repo = Path(os.environ.get("REPO", ".")).resolve()
    base = os.environ.get("BASE_SHA", "").strip()
    head = os.environ.get("HEAD_SHA", "HEAD").strip() or "HEAD"
    main_ref = os.environ.get("MAIN_REF", base).strip()
    body = os.environ.get("PR_BODY")
    if body is None:
        body_file = os.environ.get("PR_BODY_FILE", "").strip()
        body = Path(body_file).read_text(encoding="utf-8") if body_file else ""
    if not base:
        print("BASE_SHA is not set. The guardrails workflow must pass the pull request base commit.")
        return 1
    if not main_ref:
        print("MAIN_REF is not set, so the daily sitemap count on main cannot be read.")
        return 1
    failures = evaluate(repo, base, head, body or "", main_ref, pacific_today())
    if failures:
        print("Guardrail check failed.\n")
        for number, message in enumerate(failures, 1):
            print(f"{number}. {message}\n")
        return 1
    print("Guardrail check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
