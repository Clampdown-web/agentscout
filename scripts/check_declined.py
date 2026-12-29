#!/usr/bin/env python3
"""Fail when a declined submission is still published.

Reads data/declined_tools.json. Exits non-zero when tools.json or a real
tools/*.html page matches a declined slug, name, or website domain.
A redirect stub (meta refresh) is not a listing and is ignored.

Future declines are added by appending to data/declined_tools.json.
See docs/pipeline.md, "Declined submissions".

  python3 scripts/check_declined.py [repo_root]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from declined_tools import host_key, match_fields

_URL = re.compile(r"https?://[^\s\"'<>]+", re.I)
_H1 = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.I | re.S)
_SPAN = re.compile(r"<span\b[^>]*>(.*?)</span>", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")


def is_redirect_stub(text: str) -> bool:
    head = (text or "")[:4000].lower()
    return 'http-equiv="refresh"' in head or "http-equiv='refresh'" in head


def h1_name(text: str) -> str:
    match = _H1.search(text or "")
    if not match:
        return ""
    inner = match.group(1)
    span = _SPAN.search(inner)
    chunk = span.group(1) if span else inner
    return " ".join(_TAG.sub(" ", chunk).split())


def hosts_in(text: str) -> list[str]:
    found = []
    for raw in _URL.findall(text or ""):
        cleaned = raw.rstrip(").,;")
        host = host_key(cleaned)
        if not host or host == "agentscouthq.com" or host.endswith(".agentscouthq.com"):
            continue
        found.append(cleaned)
    return found


def _publish_catalog(path: Path) -> bool:
    """True when this tree is a real catalog that must carry the declined list."""
    if not path.is_file():
        return False
    try:
        tools = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(tools, list):
        return False
    return any(isinstance(tool, dict) and str(tool.get("slug") or "").strip() for tool in tools)


def problems(root: Path | str) -> list[str]:
    root = Path(root)
    listing = root / "data" / "declined_tools.json"
    catalog = root / "tools.json"
    if not listing.is_file():
        if _publish_catalog(catalog):
            return ["data/declined_tools.json is missing"]
        return []
    try:
        entries = json.loads(listing.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"data/declined_tools.json is not valid JSON ({exc})"]
    if not isinstance(entries, list):
        return ["data/declined_tools.json must be a list of declined tools"]
    out: list[str] = []
    if catalog.is_file():
        try:
            tools = json.loads(catalog.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            out.append(f"tools.json is not valid JSON ({exc})")
            tools = []
        if isinstance(tools, list):
            for tool in tools:
                if not isinstance(tool, dict):
                    continue
                hit = match_fields(
                    slug=tool.get("slug") or "",
                    name=tool.get("name") or "",
                    hosts=[tool.get("url") or "", tool.get("website") or ""],
                    entries=entries,
                )
                if hit:
                    shown = tool.get("name") or tool.get("slug") or "a tool"
                    out.append(f"tools.json lists {shown} ({hit['why']}): {hit['reason']}")
    pages = root / "tools"
    if pages.is_dir():
        for page in sorted(pages.glob("*.html")):
            text = page.read_text(encoding="utf-8", errors="replace")
            if is_redirect_stub(text):
                continue
            hit = match_fields(
                slug=page.stem,
                name=h1_name(text),
                hosts=hosts_in(text),
                entries=entries,
            )
            if hit:
                rel = page.relative_to(root).as_posix()
                out.append(f"{rel} matches {hit['label']} ({hit['why']}): {hit['reason']}")
    return out


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0]) if args else Path(__file__).resolve().parents[1]
    found = problems(root)
    if found:
        print(f"DECLINED: {len(found)} match(es)")
        for line in found:
            print(f"DECLINED: {line}")
        return 1
    print("declined check: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
