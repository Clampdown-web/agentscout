#!/usr/bin/env python3
"""Block thin new listings. An existing page that becomes indexable is report-only.

Reads docs/LISTING_RULES.md thresholds from data/listing_rules.json.

Blocks (exit 1) apply only to a new listing that misses the new-listing
minimum. A page that is already on main, including one that flips from
noindex to indexable, is report-only. The Nov 4 thin-page rule no longer
blocks that flip.

A row with copy_source of directory or research is reported until CEO Grok or
the SEO bot sets copy_reviewed. That flag does not noindex the page and does
not fail the run. A listing that is already indexable stays indexable: the
directory flag, a short description, and a repeated sentence are report-only.
maker_submitted is not the hold key.

Paid Fast-Track listings are enriched by enrich_fast_track_before_flip
before a flip is judged. The gate does not fail the run for those listings.

  python3 scripts/guards/listing_quality_gate.py
  python3 scripts/guards/listing_quality_gate.py --base origin/main --head HEAD

Exit 1 prints one plain-English reason per blocked listing and writes
reports/listing-quality.md. Exit 0 means nothing was blocked.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

MODULE_ROOT = Path(__file__).resolve().parents[2]
WORD_RE = re.compile(r"[A-Za-z0-9']+")
REPORT_NAME = "listing-quality.md"
ONE_LINER_REASON = (
    "the page repeats one sentence: the description matches the About text, "
    "the FAQ answer, and the meta description, and there is no other sentence about this tool"
)

# Template lines the page builder adds around a one-line description.
BOILERPLATE = (
    "is listed in our",
    "aimed at",
    "as the maker states",
    "we last checked",
    "has not verified",
    "hasn't verified",
    "have not verified",
    "check the official site",
    "similar tools include",
    "facts from our link-checked",
    "not verified yet",
    "see the official site",
    "people and teams who want a ready-to-use",
    "developers and teams building with",
    "open-source tools are free to use",
    "open source tools are free to use",
)

STOCK_AUDIENCE = (
    "developers and teams building with",
    "people and teams who want a ready-to-use",
    "for builders",
    "ready to use",
)

DEFAULT_RULES: dict[str, Any] = {
    "min_description_chars": 120,
    "min_description_words": 20,
    "min_unique_sentences_for_index": 4,
    "min_product_sentences": 4,
    "new_listing_minimum": {
        "min_description_chars": 120,
        "min_description_words": 20,
        "min_product_sentences": 4,
        "require_feature_or_audience": True,
        "forbid_raw_urls_in_main_copy": True,
        "forbid_tech_strings_in_main_copy": True,
        "require_pricing_verified_at_source": True,
        "require_pricing_check_date": True,
        "forbid_invented_details": True,
        "applies_to": ["add_tools", "morning_pipeline", "daily discovery", "maker submissions"],
    },
    "min_sentence_words": 4,
    "near_duplicate_jaccard": 0.82,
    "review_sources": ["directory", "research"],
    "copy_source_field": "copy_source",
    "copy_reviewed_field": "copy_reviewed",
    "allowed_reviewers": ["CEO Grok", "SEO bot"],
    "explicit_pricing_note_chars": 40,
    "unverified_pricing": ["", "see site", "unknown", "not verified", "n/a", "none"],
    "daily_free_indexable_cap": 2,
}


@dataclass
class Result:
    blocks: list[str] = field(default_factory=list)
    holds: list[str] = field(default_factory=list)
    reports: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    samples: dict[str, list[str]] = field(default_factory=dict)
    prepared_fast_track: list[str] = field(default_factory=list)
    step_order: list[str] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        return 1 if self.blocks else 0


def load_rules(repo: Path | None = None) -> dict[str, Any]:
    """Thresholds from data/listing_rules.json, filled in with the defaults."""
    rules = json.loads(json.dumps(DEFAULT_RULES))
    path: Path | None = None
    if repo is not None:
        candidate = Path(repo) / "data" / "listing_rules.json"
        if candidate.is_file():
            path = candidate
    if path is None:
        fallback = MODULE_ROOT / "data" / "listing_rules.json"
        if fallback.is_file():
            path = fallback
    if path is None:
        return rules
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(loaded, dict):
        rules.update(loaded)
    return rules


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "diff.renames=false", "-C", str(repo), *args],
        capture_output=True,
        text=True,
    )


def _rev(repo: Path, name: str) -> str | None:
    if not name or name == "WORKTREE":
        return "WORKTREE" if name == "WORKTREE" else None
    result = _git(repo, "rev-parse", "--verify", "--quiet", name)
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _show(repo: Path, rev: str, path: str) -> str | None:
    if rev == "WORKTREE":
        file = repo / path
        if not file.is_file():
            return None
        return file.read_text(encoding="utf-8")
    result = _git(repo, "show", f"{rev}:{path}")
    if result.returncode != 0:
        return None
    return result.stdout


def _load_json(text: str | None, default: Any) -> Any:
    if not text or not text.strip():
        return default
    return json.loads(text)


def _by_slug(data: Any) -> dict[str, dict]:
    if isinstance(data, dict):
        data = data.get("tools") or data.get("items") or []
    out: dict[str, dict] = {}
    if not isinstance(data, list):
        return out
    for item in data:
        if isinstance(item, dict) and item.get("slug"):
            out[str(item["slug"])] = item
    return out


def _merge_rich(rich: Any, extras: Any) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if isinstance(rich, dict):
        for key, value in rich.items():
            out[str(key)] = dict(value) if isinstance(value, dict) else {}
    if not isinstance(extras, dict):
        return out
    for slug, add in extras.items():
        if not isinstance(add, dict):
            continue
        base = out.get(str(slug))
        if not base:
            out[str(slug)] = dict(add)
            continue
        merged = dict(base)
        for key, value in add.items():
            if key == "faq" and merged.get("faq") and value:
                have = set()
                for question in merged["faq"]:
                    if isinstance(question, (list, tuple)) and question:
                        have.add(question[0])
                extra_q = []
                for question in value:
                    if isinstance(question, (list, tuple)) and question and question[0] not in have:
                        extra_q.append(question)
                merged["faq"] = list(merged["faq"]) + extra_q
            else:
                merged[key] = value
        out[str(slug)] = merged
    return out


def load_side(repo: Path, rev: str) -> tuple[dict[str, dict], dict[str, dict]]:
    tools = _by_slug(_load_json(_show(repo, rev, "tools.json"), []))
    rich = _merge_rich(
        _load_json(_show(repo, rev, "tool_rich.json"), {}),
        _load_json(_show(repo, rev, "data/quality_tool_extras.json"), {}),
    )
    return tools, rich


def words(text: str) -> list[str]:
    return WORD_RE.findall(text or "")


def normalize(text: str) -> str:
    lowered = (text or "").lower()
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"[\n\r]+|(?<=[.!?])\s+", text or "")
    return [part.strip() for part in parts if part and part.strip()]


def _jaccard(left: str, right: str) -> float:
    a, b = set(left.split()), set(right.split())
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def nearly(left: str, right: str, threshold: float) -> bool:
    a, b = normalize(left), normalize(right)
    if not a or not b:
        return False
    if a == b:
        return True
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    if shorter in longer and len(shorter) / max(len(longer), 1) >= 0.85:
        return True
    return _jaccard(a, b) >= threshold


def _boilerplate(sentence: str) -> bool:
    norm = normalize(sentence)
    return any(phrase in norm for phrase in BOILERPLATE)


def _as_text(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]
    return []


def _faq_answers(rich: dict) -> list[str]:
    answers: list[str] = []
    for item in rich.get("faq") or []:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            answers.append(str(item[1]))
        elif isinstance(item, dict):
            answers.append(str(item.get("a") or item.get("answer") or ""))
    return [answer for answer in answers if answer.strip()]


def _description_sentences(tool: dict) -> list[str]:
    return [sentence for sentence in split_sentences(tool.get("description") or "") if sentence.strip()]


def _other_sentences(tool: dict, rich: dict, rules: dict) -> list[str]:
    """Tool-specific sentences that are not the description repeated and not template lines."""
    threshold = float(rules["near_duplicate_jaccard"])
    minimum = int(rules["min_sentence_words"])
    described = _description_sentences(tool)
    chunks: list[str] = []
    chunks.extend(_as_text(rich.get("long")))
    chunks.extend(_as_text(rich.get("who")))
    chunks.extend(_as_text(rich.get("features")))
    chunks.extend(_as_text(rich.get("pros")))
    chunks.extend(_as_text(rich.get("cons")))
    chunks.extend(_as_text(rich.get("setup")))
    chunks.extend(_faq_answers(rich))
    chunks.extend(_as_text(tool.get("pricing_detail")))
    chunks.extend(_as_text(tool.get("pricing_note")))
    chunks.extend(_as_text(rich.get("pricing")))
    found: list[str] = []
    for chunk in chunks:
        for sentence in split_sentences(chunk):
            if len(words(sentence)) < minimum:
                continue
            if _boilerplate(sentence):
                continue
            if any(nearly(sentence, described_sentence, threshold) for described_sentence in described):
                continue
            if any(nearly(sentence, earlier, threshold) for earlier in found):
                continue
            found.append(sentence)
    return found


def is_listing(tool: dict) -> bool:
    """A copy record includes a description. Partial guardrail rows do not."""
    return isinstance(tool, dict) and bool(tool.get("slug")) and "description" in tool


def is_fast_track(tool: dict) -> bool:
    if not isinstance(tool, dict):
        return False
    if tool.get("fast_track"):
        return True
    tier = str(tool.get("listing_tier") or tool.get("tier") or "").lower().replace("-", "_")
    return tier == "fast_track"


def review_ok(value: Any, rules: dict) -> bool:
    if not isinstance(value, dict):
        return False
    date = str(value.get("date") or "").strip()
    reviewer = str(value.get("reviewer") or "").strip().lower()
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return False
    allowed = {str(name).strip().lower() for name in rules.get("allowed_reviewers") or []}
    return reviewer in allowed


def stamp_copy_source(entry: dict, source: str) -> dict:
    """Set copy_source on a new import when the source is exactly directory or research.

    maker_submitted is not consulted. A wider label such as a research sweep
    does not match.
    """
    label = str(source or "").strip().lower()
    if label in ("directory", "research"):
        entry["copy_source"] = label
    return entry


def copy_source_of(tool: dict, rules: dict) -> str:
    field_name = str(rules.get("copy_source_field") or "copy_source")
    return str(tool.get(field_name) or "").strip().lower()


def is_held(tool: dict, rules: dict | None = None) -> bool:
    """Hold only an explicit copy_source of directory or research.

    maker_submitted is ignored. A null maker flag on a Reviewed submission
    must not hold the row.
    """
    rules = rules or load_rules()
    if not isinstance(tool, dict):
        return False
    source = copy_source_of(tool, rules)
    sources = {str(item).strip().lower() for item in rules.get("review_sources") or []}
    if source not in sources:
        return False
    field_name = str(rules.get("copy_reviewed_field") or "copy_reviewed")
    return not review_ok(tool.get(field_name), rules)


def held_slugs(
    tools: Any,
    rules: dict | None = None,
    published: set[str] | None = None,
) -> list[str]:
    """Unpublished directory or research slugs, for the report.

    The build does not noindex these slugs. published is the set of listings
    that already have an indexable page. Those are left out of this list.
    A directory or research flag on a live page is report-only.
    """
    rules = rules or load_rules()
    live = published or set()
    rows = tools.values() if isinstance(tools, dict) else tools
    slugs: list[str] = []
    for tool in rows or []:
        if not isinstance(tool, dict) or not tool.get("slug") or not is_held(tool, rules):
            continue
        slug = str(tool["slug"])
        if slug in live:
            continue
        slugs.append(slug)
    return slugs


def enrich_fast_track_before_flip(tools: Any, rich: dict | None = None) -> dict[str, dict]:
    """Enrichment step for paid Fast-Track listings. Call this before a flip.

    Returns slug to the enriched record already stored for that tool.
    Does not write catalog files and does not invent copy. The flip check
    reads this map so same-day Fast-Track delivery is not rejected first.
    """
    rich = rich or {}
    rows = tools.values() if isinstance(tools, dict) else tools
    prepared: dict[str, dict] = {}
    for tool in rows or []:
        if not isinstance(tool, dict) or not is_fast_track(tool):
            continue
        slug = str(tool.get("slug") or "").strip()
        if not slug:
            continue
        record = rich.get(slug) if isinstance(rich, dict) else None
        prepared[slug] = record if isinstance(record, dict) else {}
    return prepared


def length_problem(tool: dict, rules: dict) -> str | None:
    description = str(tool.get("description") or "").strip()
    count_chars = len(description)
    count_words = len(words(description))
    minimum_chars = int(rules["min_description_chars"])
    minimum_words = int(rules["min_description_words"])
    if count_chars >= minimum_chars and count_words >= minimum_words:
        return None
    return (
        f"the description is {count_chars} characters and {count_words} words, "
        f"under the minimum of {minimum_chars} characters and {minimum_words} words"
    )


def is_repeated_one_liner(tool: dict, rich: dict, rules: dict) -> bool:
    described = _description_sentences(tool)
    threshold = float(rules["near_duplicate_jaccard"])
    unique: list[str] = []
    for sentence in described:
        if any(nearly(sentence, earlier, threshold) for earlier in unique):
            continue
        unique.append(sentence)
    if len(unique) >= 2:
        return False
    return len(_other_sentences(tool, rich or {}, rules)) == 0


def pricing_ok(tool: dict, rich: dict, rules: dict) -> bool:
    unverified = {str(item).strip().lower() for item in rules.get("unverified_pricing") or []}
    label = str(tool.get("pricing") or "").strip().lower()
    if label not in unverified:
        return True
    note_floor = int(rules["explicit_pricing_note_chars"])
    notes = _as_text(tool.get("pricing_detail")) + _as_text(tool.get("pricing_note"))
    notes += _as_text(rich.get("pricing"))
    for note in notes:
        if len(note.strip()) < note_floor:
            continue
        if _boilerplate(note):
            continue
        return True
    if rich.get("pricing_v"):
        return True
    return False


def has_feature_or_audience(tool: dict, rich: dict, rules: dict) -> bool:
    threshold = float(rules["near_duplicate_jaccard"])
    described = _description_sentences(tool) or [str(tool.get("description") or "")]
    for feature in _as_text(rich.get("features")):
        if len(words(feature)) < 3:
            continue
        if _boilerplate(feature):
            continue
        if any(nearly(feature, sentence, threshold) for sentence in described):
            continue
        return True
    who = " ".join(_as_text(rich.get("who")))
    if len(words(who)) >= 8 and not any(phrase in normalize(who) for phrase in STOCK_AUDIENCE):
        return True
    detail = " ".join(_as_text(tool.get("audience_detail")))
    if len(words(detail)) >= 8 and not any(phrase in normalize(detail) for phrase in STOCK_AUDIENCE):
        return True
    return False


def enrichment_gaps(tool: dict, rich: dict, rules: dict) -> list[str]:
    gaps: list[str] = []
    extras = _other_sentences(tool, rich or {}, rules)
    need = int(rules["min_unique_sentences_for_index"])
    if len(extras) < need:
        gaps.append(
            f"it has {len(extras)} tool-specific sentences that are not the description repeated, "
            f"and the minimum is {need}"
        )
    if not pricing_ok(tool, rich or {}, rules):
        gaps.append("pricing is not verified and there is no explicit pricing note")
    if not has_feature_or_audience(tool, rich or {}, rules):
        gaps.append("it has no feature or audience detail beyond the template")
    return gaps


def _label(tool: dict) -> str:
    slug = str(tool.get("slug") or "")
    name = str(tool.get("name") or "").strip()
    if name and name != slug:
        return f"{name} ({slug})"
    return slug


def _copy_token(tool: dict, rich: dict) -> str:
    payload = {
        "description": str(tool.get("description") or "").strip(),
        "pricing": str(tool.get("pricing") or "").strip(),
        "pricing_detail": str(tool.get("pricing_detail") or "").strip(),
        "pricing_note": str(tool.get("pricing_note") or "").strip(),
        "long": rich.get("long"),
        "who": rich.get("who"),
        "features": rich.get("features"),
        "pros": rich.get("pros"),
        "cons": rich.get("cons"),
        "setup": rich.get("setup"),
        "faq": rich.get("faq"),
        "rich_pricing": rich.get("pricing"),
    }
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)


def _clean_git_path(line: str) -> str:
    text = line.strip().replace("\\", "/")
    if text.startswith("./"):
        text = text[2:]
    marker = "tools/"
    pos = text.find(marker)
    if pos == -1:
        return text
    return text[pos:]


def _noindex_paths(repo: Path, rev: str) -> set[str]:
    pattern = 'name="robots" content="noindex'
    if rev == "WORKTREE":
        tools = repo / "tools"
        if not tools.is_dir():
            return set()
        result = subprocess.run(
            ["grep", "-l", "-r", "--include=*.html", pattern, "tools"],
            cwd=repo,
            capture_output=True,
            text=True,
        )
        if result.returncode not in (0, 1):
            raise RuntimeError((result.stderr or "could not scan tool pages").strip())
        return {_clean_git_path(line) for line in result.stdout.splitlines() if line.strip()}
    result = _git(repo, "grep", "-l", "-e", pattern, rev, "--", "tools")
    if result.returncode not in (0, 1):
        detail = (result.stderr or result.stdout or "git grep failed").strip()
        raise RuntimeError(f"Could not read noindex pages at {rev}. {detail}")
    return {_clean_git_path(line) for line in result.stdout.splitlines() if line.strip()}


def _tool_pages(repo: Path, rev: str) -> set[str]:
    if rev == "WORKTREE":
        tools = repo / "tools"
        if not tools.is_dir():
            return set()
        return {f"tools/{path.name}" for path in tools.glob("*.html")}
    result = _git(repo, "ls-tree", "-r", "--name-only", rev, "tools")
    if result.returncode != 0:
        detail = (result.stderr or "git ls-tree failed").strip()
        raise RuntimeError(f"Could not list tool pages at {rev}. {detail}")
    pages = set()
    for line in result.stdout.splitlines():
        path = _clean_git_path(line)
        if path.startswith("tools/") and path.endswith(".html"):
            pages.add(path)
    return pages


def _slug(path: str) -> str | None:
    path = _clean_git_path(path)
    if not path.startswith("tools/") or not path.endswith(".html"):
        return None
    return path[len("tools/") : -len(".html")]


def index_flips(repo: Path, base: str, head: str) -> set[str]:
    """Slugs whose page is indexable on head and was noindex or absent on base."""
    base_pages = _tool_pages(repo, base)
    base_noindex = _noindex_paths(repo, base)
    head_pages = _tool_pages(repo, head)
    head_noindex = _noindex_paths(repo, head)
    flipped: set[str] = set()
    for path in head_pages:
        if path in head_noindex:
            continue
        if path not in base_pages or path in base_noindex:
            slug = _slug(path)
            if slug:
                flipped.add(slug)
    return flipped


def indexable_slugs(repo: Path, rev: str) -> set[str]:
    pages = _tool_pages(repo, rev)
    noindex = _noindex_paths(repo, rev)
    slugs = set()
    for path in pages - noindex:
        slug = _slug(path)
        if slug:
            slugs.add(slug)
    return slugs


def _join(reasons: list[str]) -> str:
    return "; ".join(reasons)


_URL_RE = re.compile(r"https?://|www\.", re.I)
_VERSION_RE = re.compile(r"\b(?:v|version\s+)?\d+\.\d+\.\d+\b", re.I)
_SNAKE_RE = re.compile(r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b")
_IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_CHECK_DATE_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b"
    r"|\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}\b"
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\b",
    re.I,
)


def _main_copy_chunks(tool: dict, rich: dict) -> list[str]:
    chunks: list[str] = [str(tool.get("description") or "")]
    chunks.extend(_as_text(rich.get("long")))
    chunks.extend(_as_text(rich.get("who")))
    chunks.extend(_as_text(rich.get("features")))
    chunks.extend(_as_text(rich.get("pros")))
    chunks.extend(_as_text(rich.get("cons")))
    chunks.extend(_faq_answers(rich))
    chunks.extend(_as_text(tool.get("pricing_detail")))
    chunks.extend(_as_text(tool.get("pricing_note")))
    chunks.extend(_as_text(rich.get("pricing")))
    return [chunk for chunk in chunks if chunk.strip()]


def product_sentences(tool: dict, rich: dict, rules: dict) -> list[str]:
    """Unique product sentences in the main copy. Template lines do not count."""
    minimum = int(rules["min_sentence_words"])
    threshold = float(rules["near_duplicate_jaccard"])
    found: list[str] = []
    for chunk in _main_copy_chunks(tool, rich or {}):
        for sentence in split_sentences(chunk):
            if len(words(sentence)) < minimum:
                continue
            if _boilerplate(sentence):
                continue
            if any(nearly(sentence, earlier, threshold) for earlier in found):
                continue
            found.append(sentence)
    return found


def _new_minimum(rules: dict) -> dict[str, Any]:
    raw = rules.get("new_listing_minimum")
    return raw if isinstance(raw, dict) else {}


def new_listing_problems(tool: dict, rich: dict, rules: dict) -> list[str]:
    """Failures of the new-upload minimum. Empty when the listing may publish."""
    if not is_listing(tool):
        return []
    spec = _new_minimum(rules)
    problems: list[str] = []
    length = length_problem(tool, rules)
    if length:
        problems.append(length)
    need = int(spec.get("min_product_sentences") or rules.get("min_product_sentences") or 4)
    count = len(product_sentences(tool, rich or {}, rules))
    if count < need:
        noun = "sentence" if count == 1 else "sentences"
        problems.append(f"it has {count} product-specific {noun}, and a new listing needs at least {need}")
    if spec.get("require_feature_or_audience", True) and not has_feature_or_audience(tool, rich or {}, rules):
        problems.append("it has no feature or audience detail")
    blob = "\n".join(_main_copy_chunks(tool, rich or {}))
    if spec.get("forbid_raw_urls_in_main_copy", True) and _URL_RE.search(blob):
        problems.append("the main copy contains a raw URL")
    tech = []
    if spec.get("forbid_tech_strings_in_main_copy", True):
        if _VERSION_RE.search(blob):
            tech.append("a version string")
        if _SNAKE_RE.search(blob):
            tech.append("a snake_case tech string")
        if _IP_RE.search(blob):
            tech.append("an IP address")
    if tech:
        problems.append("the main copy contains " + " and ".join(tech))
    unverified = {str(item).strip().lower() for item in rules.get("unverified_pricing") or []}
    label = str(tool.get("pricing") or "").strip().lower()
    notes = " ".join(
        _as_text(tool.get("pricing_detail"))
        + _as_text(tool.get("pricing_note"))
        + _as_text(tool.get("pricing_checked"))
        + _as_text(rich.get("pricing"))
    )
    if spec.get("require_pricing_verified_at_source", True) and label in unverified:
        problems.append("pricing is not verified at the source")
    if spec.get("require_pricing_check_date", True) and not _CHECK_DATE_RE.search(notes):
        problems.append("the pricing check date is not recorded")
    if is_repeated_one_liner(tool, rich or {}, rules):
        problems.append(ONE_LINER_REASON)
    return problems


def classify_listing(
    tool: dict,
    rich: dict,
    rules: dict,
    *,
    new: bool,
    edited: bool,
    flip: bool,
    fast_track: bool,
    published: bool = False,
) -> tuple[str | None, str]:
    """Return (kind, message). kind is block, hold, report, or None.

    published means the page is already indexable. Those listings are
    report-only for the directory flag, a short description, and a repeated
    sentence. A hold is only for a listing that is not yet published.
    """
    if new and is_listing(tool):
        problems = new_listing_problems(tool, rich, rules)
        if problems:
            return "block", (
                f"Blocked {_label(tool)}: this new listing is held out of publishing and flagged for owner review. "
                f"{_join(problems)}."
            )
    length = length_problem(tool, rules) if is_listing(tool) else None
    repeated = is_repeated_one_liner(tool, rich, rules) if is_listing(tool) else False
    if is_held(tool, rules):
        source = copy_source_of(tool, rules)
        if published:
            bits = [
                f"copy_source is {source} and copy_reviewed has not been set by CEO Grok or the SEO bot"
            ]
            if length:
                bits.append(length)
            if repeated:
                bits.append(ONE_LINER_REASON)
            return "report", (
                f"Report only, {_label(tool)}: {_join(bits)}. "
                f"This listing is already indexable, so it is not held and it stays in the index. "
                f"It does not fail the build or the pull request."
            )
        message = (
            f"Held {_label(tool)}: copy_source is {source} and copy_reviewed has not been set "
            f"by CEO Grok or the SEO bot. This listing is not yet published. It is not kept out of the index. "
            f"It does not fail the build or the pull request."
        )
        return "hold", message

    floor = new or flip
    reasons: list[str] = []
    gaps = enrichment_gaps(tool, rich, rules) if flip and is_listing(tool) else []
    if floor and length:
        reasons.append(length)
    if floor and repeated:
        reasons.append(ONE_LINER_REASON)
    if flip and gaps:
        reasons.append(
            "it does not have the enriched content required to become indexable: " + _join(gaps)
        )
    if not reasons and edited and is_listing(tool):
        edit_bits = []
        if length:
            edit_bits.append(length)
        if repeated:
            edit_bits.append(ONE_LINER_REASON)
        if edit_bits:
            message = (
                f"Report only, {_label(tool)}: {_join(edit_bits)}. "
                f"This listing already exists, so this edit is not blocked."
            )
            return "report", message
        return None, ""
    if not reasons:
        return None, ""

    if fast_track and not new:
        message = (
            f"Report only, {_label(tool)}: {_join(reasons)}. "
            f"Paid Fast-Track enrichment runs before the index flip, so this existing listing does not fail the build."
        )
        return "report", message

    if flip and not new:
        return "report", (
            f"Report only, {_label(tool)}: the page flips from noindex to indexable; {_join(reasons)}. "
            f"The thin-page rule no longer blocks an existing page. It does not fail the build or the pull request."
        )

    if flip and new:
        lead = "this new listing flips from noindex to indexable"
    else:
        lead = "this new listing"
    return "block", f"Blocked {_label(tool)}: {lead}; {_join(reasons)}."


def _sample(bucket: dict[str, list[str]], key: str, slug: str, limit: int = 15) -> None:
    rows = bucket.setdefault(key, [])
    if len(rows) < limit:
        rows.append(slug)


def _tally(
    tool: dict,
    rich: dict,
    rules: dict,
    *,
    indexable: bool,
    counts: dict[str, int],
    samples: dict[str, list[str]],
    prefix: str,
) -> None:
    slug = str(tool.get("slug") or "")
    if is_listing(tool) and length_problem(tool, rules):
        counts[prefix + "short"] = counts.get(prefix + "short", 0) + 1
        _sample(samples, prefix + "short", slug)
    if is_listing(tool) and is_repeated_one_liner(tool, rich, rules):
        counts[prefix + "one_liner"] = counts.get(prefix + "one_liner", 0) + 1
        _sample(samples, prefix + "one_liner", slug)
    if is_held(tool, rules):
        counts[prefix + "hold"] = counts.get(prefix + "hold", 0) + 1
        _sample(samples, prefix + "hold", slug)
    if indexable and is_listing(tool) and enrichment_gaps(tool, rich, rules):
        counts[prefix + "thin_indexable"] = counts.get(prefix + "thin_indexable", 0) + 1
        _sample(samples, prefix + "thin_indexable", slug)


def evaluate(repo: Path, base: str, head: str = "WORKTREE", rules: dict | None = None) -> Result:
    """Compare head with base. Blocks are new failures and bad flips only."""
    repo = Path(repo)
    rules = rules or load_rules(repo)
    result = Result()
    base_tools, base_rich = load_side(repo, base)
    head_tools, head_rich = load_side(repo, head)

    # Enrichment is the step before any Fast-Track flip is judged.
    prepared = enrich_fast_track_before_flip(head_tools, head_rich)
    result.prepared_fast_track = sorted(prepared)
    result.step_order = ["enrich_fast_track_before_flip", "flip_check"]

    flipped = index_flips(repo, base, head)
    live = indexable_slugs(repo, head)
    # Already indexable on the base (main). Those pages stay up.
    published = indexable_slugs(repo, base)

    for slug, tool in head_tools.items():
        rich = head_rich.get(slug) or {}
        indexable = slug in live
        _tally(tool, rich, rules, indexable=indexable, counts=result.counts, samples=result.samples, prefix="catalog_")
        if indexable:
            _tally(tool, rich, rules, indexable=True, counts=result.counts, samples=result.samples, prefix="live_")
        if not is_listing(tool) and not is_held(tool, rules):
            continue
        new = slug not in base_tools
        previous = base_tools.get(slug) or {}
        previous_rich = base_rich.get(slug) or {}
        edited = (not new) and _copy_token(tool, rich) != _copy_token(previous, previous_rich)
        flip = slug in flipped
        fast = slug in prepared
        # A Fast-Track flip reads the enriched record from the step above.
        if fast and flip:
            rich = prepared.get(slug) or rich
        kind, message = classify_listing(
            tool,
            rich,
            rules,
            new=new,
            edited=edited,
            flip=flip,
            fast_track=fast,
            published=slug in published,
        )
        if kind == "block" and message:
            result.blocks.append(message)
        elif kind == "hold" and message:
            result.holds.append(message)
        elif kind == "report" and message:
            result.reports.append(message)
    result.blocks.sort()
    result.holds.sort()
    result.reports.sort()
    return result


def blocks_for_new_listing(tool: dict, rich: dict | None = None, rules: dict | None = None) -> list[str]:
    """Ingest check. Holds and Fast-Track rows are not failures."""
    rules = rules or load_rules()
    if not is_listing(tool):
        return []
    kind, message = classify_listing(
        tool,
        rich or {},
        rules,
        new=True,
        edited=False,
        flip=False,
        fast_track=is_fast_track(tool),
    )
    if kind == "block" and message:
        return [message]
    return []


def fast_track_precheck(
    tool: dict,
    rich: dict | None = None,
    rules: dict | None = None,
    *,
    logo_problem=None,
    check_link=None,
    takedown_blocked=None,
    decision_problem=None,
    payment: dict | None = None,
) -> list[str]:
    """The same validation free listings get, run explicitly for one paid
    Fast-Track row before it publishes.

    Why this exists: classify_listing() treats a Fast-Track row that is
    not new as report-only (paid enrichment runs before the index flip),
    so a Fast-Track publish that only runs the gate would slip past the
    new-listing minimum, the enrichment bar, the logo gate, and the link
    check. The publish path (scripts/fast_track_publish.py, and the
    morning sweep in scripts/fasttrack_autopublish.py) must call this
    directly instead of relying on the gate.

    Checks, in order (all from the audit of origin/main 79f839a0fd3):
    new-listing minimum (new_listing_problems), enrichment gaps
    (enrichment_gaps), logo (build_logocheck.problem), link
    (check_mcp_links.check_link / check_tool_links.py), takedown
    blocklist (data/takedown_blocklist.json), decision guard
    (decision_guard.py), and the payment itself ($15, livemode, a
    payment id). Returns a list of problem strings; empty means the row
    may publish.

    The repo checkers are injected as callables so the publish path can
    pass the real ones and the tests can pass stubs:
    - logo_problem(tool) -> str | None
    - check_link(url) -> str | None (a problem string, or None/False)
    - takedown_blocked(name=, url=, website=, slug=, repo=) -> bool
    - decision_problem(tool, rich) -> str | None
    When a checker is not injected, it is lazy-imported by the audit's
    name; when the import fails the check is reported as a problem
    (fail closed: a paid row never publishes unchecked). The payment
    check runs only when a payment dict is passed.
    """
    rules = rules or load_rules()
    rich = rich or {}
    problems: list[str] = []
    if not is_listing(tool):
        return ["not a listing row (missing slug or description)"]
    problems.extend(new_listing_problems(tool, rich, rules))
    problems.extend(enrichment_gaps(tool, rich, rules))

    if logo_problem is None:
        try:
            from build_logocheck import problem as _logo_problem

            logo_problem = _logo_problem
        except Exception:
            problems.append("logo check (build_logocheck.problem) is not available in this checkout")
            logo_problem = None
    if logo_problem is not None:
        try:
            found = logo_problem(tool)
        except Exception as exc:
            problems.append(f"logo check failed ({type(exc).__name__}: {exc})")
        else:
            if found:
                problems.append(str(found))

    url = str(tool.get("website") or tool.get("url") or "").strip()
    if check_link is None:
        try:
            from check_mcp_links import check_link as _check_link

            check_link = _check_link
        except Exception:
            problems.append("link check (check_mcp_links.check_link) is not available in this checkout")
            check_link = None
    if check_link is not None:
        if not url:
            problems.append("no website URL to link-check")
        else:
            try:
                found = check_link(url)
            except Exception as exc:
                problems.append(f"link check failed ({type(exc).__name__}: {exc})")
            else:
                if found:
                    problems.append(str(found))

    if takedown_blocked is None:
        try:
            from takedown_blocklist import blocked as _blocked

            takedown_blocked = _blocked
        except Exception:
            problems.append("takedown blocklist (data/takedown_blocklist.json) is not available in this checkout")
            takedown_blocked = None
    if takedown_blocked is not None:
        try:
            blocked = takedown_blocked(
                name=str(tool.get("name") or ""),
                url=url,
                website=url,
                slug=str(tool.get("slug") or ""),
                repo=str(tool.get("repo") or tool.get("github") or ""),
            )
        except Exception as exc:
            problems.append(f"takedown blocklist check failed ({type(exc).__name__}: {exc})")
        else:
            if blocked:
                problems.append("takedown blocklist")

    if decision_problem is None:
        try:
            import decision_guard as _dg

            if hasattr(_dg, "problem"):
                decision_problem = _dg.problem
            elif hasattr(_dg, "check"):
                decision_problem = _dg.check
            else:
                decision_problem = None
        except Exception:
            decision_problem = None
        if decision_problem is None:
            problems.append("decision guard (decision_guard.py) is not available in this checkout")
    if decision_problem is not None:
        try:
            found = decision_problem(tool, rich)
        except Exception as exc:
            problems.append(f"decision guard failed ({type(exc).__name__}: {exc})")
        else:
            if found:
                problems.append(str(found))

    if payment is not None:
        amount = payment.get("amount_cents", payment.get("amount"))
        if amount is not None and int(amount) != 1500:
            problems.append(f"payment is not $15 (amount_cents={amount!r})")
        if not payment.get("livemode", True):
            problems.append("payment is not livemode")
        if not str(payment.get("payment_id") or payment.get("id") or "").strip():
            problems.append("payment id is missing")
    return problems


def blocking_messages(repo: Path, base: str, head: str) -> list[str]:
    """Plain-English block lines for the pull-request guard. Holds are omitted."""
    try:
        return evaluate(repo, base, head).blocks
    except (RuntimeError, json.JSONDecodeError) as exc:
        return [f"Listing quality gate could not read the catalog. {exc}"]


def _default_base(repo: Path) -> str:
    env = os.environ.get("BASE_SHA", "").strip()
    if env:
        return env
    for name in ("origin/main", "main", "HEAD"):
        if _rev(repo, name):
            return name
    return ""


def render_report(result: Result, rules: dict) -> str:
    def line(title: str, key: str) -> str:
        count = result.counts.get(key, 0)
        sample = ", ".join(result.samples.get(key) or []) or "(none)"
        return f"- {title}: {count}. Examples: {sample}."

    live = [
        line("Short description", "live_short"),
        line("One repeated sentence", "live_one_liner"),
        line("Already indexable, copy_source directory or research, report only", "live_hold"),
        line("Indexable page under the enrichment bar", "live_thin_indexable"),
    ]
    catalog = [
        line("Short description", "catalog_short"),
        line("One repeated sentence", "catalog_one_liner"),
        line("copy_source directory or research without a review", "catalog_hold"),
    ]
    blocked = "\n".join(f"- {item}" for item in result.blocks) or "- None."
    held = "\n".join(f"- {item}" for item in result.holds) or "- None."
    reported = "\n".join(f"- {item}" for item in result.reports[:40]) or "- None."
    extra = ""
    if len(result.reports) > 40:
        extra = f"\n- {len(result.reports) - 40} more report-only lines omitted."
    cap = rules.get("daily_free_indexable_cap")
    return (
        "# Listing quality report\n\n"
        "Existing listings are report-only, including a noindex-to-indexable flip. A block applies to a new listing "
        "that misses the new-listing minimum. A copy_source note does not noindex a page and does not fail the run. "
        "An already indexable page stays in the index.\n\n"
        f"Daily free indexable page cap recorded in the rules: {cap}.\n\n"
        "## Blocked\n\n"
        f"{blocked}\n\n"
        "## Held\n\n"
        f"{held}\n\n"
        "## Report-only changes\n\n"
        f"{reported}{extra}\n\n"
        "## Live indexable listings (report only)\n\n"
        + "\n".join(live)
        + "\n\n## All catalog listings (report only)\n\n"
        + "\n".join(catalog)
        + "\n"
    )


def write_report(repo: Path, result: Result, rules: dict) -> Path:
    path = repo / "reports" / REPORT_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report(result, rules), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=os.environ.get("REPO", str(MODULE_ROOT)))
    parser.add_argument("--base", default="")
    parser.add_argument("--head", default=os.environ.get("HEAD_SHA", "").strip() or "WORKTREE")
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    base = (args.base or _default_base(repo)).strip()
    head = (args.head or "WORKTREE").strip()
    if not base or _rev(repo, base) is None:
        print("No base commit. Pass --base origin/main or set BASE_SHA.")
        return 2
    if head != "WORKTREE" and _rev(repo, head) is None:
        print(f"Cannot read head revision {head}.")
        return 2
    rules = load_rules(repo)
    try:
        result = evaluate(repo, base, head, rules)
    except (RuntimeError, json.JSONDecodeError) as exc:
        print(f"Listing quality gate could not read the catalog. {exc}")
        return 1
    report = write_report(repo, result, rules)
    for number, message in enumerate(result.blocks, 1):
        print(f"{number}. {message}")
    if result.holds:
        print(f"Holds (noindex, excluded from this run, not a failure): {len(result.holds)}.")
    live_short = result.counts.get("live_short", 0)
    live_one = result.counts.get("live_one_liner", 0)
    live_hold = result.counts.get("live_hold", 0)
    live_thin = result.counts.get("live_thin_indexable", 0)
    if result.blocks:
        print(
            f"Listing quality gate blocked {len(result.blocks)} listing(s). "
            f"Live report-only counts: short {live_short}, one-liner {live_one}, "
            f"holds {live_hold}, thin indexable {live_thin}. Wrote {report}."
        )
        return 1
    print(
        f"Listing quality gate passed. "
        f"Live report-only counts: short {live_short}, one-liner {live_one}, "
        f"holds {live_hold}, thin indexable {live_thin}. Wrote {report}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
