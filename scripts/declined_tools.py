#!/usr/bin/env python3
"""Declined maker submissions.

Future declines are added by appending one object to data/declined_tools.json.
Each object has slug, name, domains, declined_on (YYYY-MM-DD), and reason.
Do not re-add a matching tool to tools.json.

A tool matches when its slug matches, its name matches (case-insensitive, exact),
or its website host matches a listed domain. Hosts drop a leading www. and ignore
the query and port. A domain entry that includes a path matches only that path,
not the rest of the host. The build skips a match and logs it. scripts/check_declined.py
fails the tree when a match is still in tools.json or on a real tools/*.html page.
See the "Declined submissions" section in docs/pipeline.md.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "data" / "declined_tools.json"


def host_key(value) -> str:
    """Registrable host: lowercase, www stripped, path and port ignored."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    host = (urlparse(raw).hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def _host_and_path(value) -> tuple[str, str]:
    """Host plus a lowercase path. An empty path means the whole host."""
    raw = str(value or "").strip()
    if not raw:
        return "", ""
    if "://" not in raw:
        raw = "https://" + raw
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    path = (parsed.path or "").rstrip("/").lower()
    return host, path


def _path_matches(rule_path: str, candidate_path: str) -> bool:
    if not rule_path:
        return True
    if not candidate_path:
        return False
    return candidate_path == rule_path or candidate_path.startswith(rule_path + "/")


def _norm_name(value) -> str:
    return " ".join(str(value or "").split()).casefold()


def load(path: Path | None = None) -> list:
    """The declined list. An unreadable file is an error, not an empty list."""
    data = json.loads((path or PATH).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("data/declined_tools.json must be a list")
    return [row for row in data if isinstance(row, dict)]


def match_fields(*, slug="", name="", hosts=(), entries=None) -> dict | None:
    """Return {why, reason, label} for the first matching declined entry."""
    rows = load() if entries is None else entries
    slug_l = str(slug or "").strip().lower()
    name_l = _norm_name(name)
    candidates = [_host_and_path(h) for h in hosts]
    candidates = [(host, path) for host, path in candidates if host]
    for entry in rows:
        reason = str(entry.get("reason") or "declined").strip() or "declined"
        label = str(entry.get("name") or entry.get("slug") or "declined tool")
        eslug = str(entry.get("slug") or "").strip().lower()
        if slug_l and eslug and slug_l == eslug:
            return {"why": f"slug {eslug}", "reason": reason, "label": label}
        ename = _norm_name(entry.get("name"))
        if name_l and ename and name_l == ename:
            return {"why": f"name {entry.get('name')}", "reason": reason, "label": label}
        for raw_domain in entry.get("domains") or []:
            rule_host, rule_path = _host_and_path(raw_domain)
            if not rule_host:
                continue
            for host, path in candidates:
                if host != rule_host or not _path_matches(rule_path, path):
                    continue
                if rule_path:
                    return {"why": f"path {rule_host}{rule_path}", "reason": reason, "label": label}
                return {"why": f"domain {rule_host}", "reason": reason, "label": label}
    return None


def tool_hosts(tool: dict) -> list:
    if not isinstance(tool, dict):
        return []
    return [tool.get("url") or "", tool.get("website") or ""]


def match_tool(tool, entries=None) -> dict | None:
    if not isinstance(tool, dict):
        return None
    return match_fields(
        slug=tool.get("slug") or "",
        name=tool.get("name") or "",
        hosts=tool_hosts(tool),
        entries=entries,
    )


def declined_tool(tool, entries=None) -> bool:
    return match_tool(tool, entries) is not None


def drop_declined(tools, entries=None) -> tuple[list, list]:
    """Split a catalog into (kept, dropped). Dropped rows carry name, slug, why, reason."""
    rows = load() if entries is None else entries
    kept = []
    dropped = []
    for tool in tools or []:
        hit = match_tool(tool, rows)
        if not hit:
            kept.append(tool)
            continue
        dropped.append({
            "name": (tool.get("name") if isinstance(tool, dict) else "") or (tool.get("slug") if isinstance(tool, dict) else "") or "?",
            "slug": (tool.get("slug") if isinstance(tool, dict) else "") or "",
            "why": hit["why"],
            "reason": hit["reason"],
        })
    return kept, dropped


def log_line(item: dict) -> str:
    name = item.get("name") or "?"
    slug = item.get("slug") or "?"
    return f"DECLINED: skipping {name} (slug {slug}); matched {item.get('why')}; {item.get('reason')}"
