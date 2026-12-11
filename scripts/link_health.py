#!/usr/bin/env python3
"""Tiered link health: who gets checked today, and when a failure becomes unavailable.

The checkers probe. This module decides the cadence, the streak, the hide, and
the maker-email queue. It does not send email. A passing check clears the
streak, the unavailable flag, and the hidden flag.

Owner policy, Dec 9 2026. See docs/link-health.md.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
NEW_DAYS = 30
SLICES = 7
UNAVAILABLE_STREAK = 3
HIDE_AFTER_DAYS = 14
FAIL = ("temporary", "dead")
KINDS = ("mcp", "directory")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEALTH_PATH = os.path.join(ROOT, "data", "link_health.json")
QUEUE_PATH = os.path.join(ROOT, "data", "maker_unavailable_queue.json")
GITHUB_PATH = os.path.join(ROOT, "data", "github.json")

_CACHE = None

ROW_KEYS = (
    "last_checked",
    "last_ok",
    "fail_streak",
    "first_failed",
    "last_status",
    "last_code",
    "last_note",
    "classification",
    "unavailable_since",
    "email_queued_on",
    "hidden_since",
    "resolved_on",
)


class Opts:
    def __init__(self):
        self.only = []
        self.mode = "tiered"
        self.dry = False
        self.missing = False


def pt_today():
    return dt.datetime.now(PT).date()


def pt_stamp():
    return dt.datetime.now(PT).strftime("%Y-%m-%d %H:%M")


def parse_args(argv):
    """--tiered is the default. --all checks every linked tool. --dry-run does not probe."""
    opts = Opts()
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--slug":
            if i + 1 >= len(argv):
                raise SystemExit("--slug needs a value")
            opts.only.append(argv[i + 1])
            i += 2
            continue
        if a.startswith("--slug="):
            opts.only.append(a.split("=", 1)[1])
            i += 1
            continue
        if a == "--all":
            opts.mode = "all"
            i += 1
            continue
        if a == "--tiered":
            opts.mode = "tiered"
            i += 1
            continue
        if a == "--dry-run":
            opts.dry = True
            i += 1
            continue
        if a == "--missing":
            opts.missing = True
            i += 1
            continue
        raise SystemExit(f"unknown arg {a}")
    return opts


def slice_index(slug):
    """Stable 0–6 bucket. SHA-256, not Python's salted hash()."""
    digest = hashlib.sha256(str(slug).encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % SLICES


def _day(value):
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = str(value or "")[:10]
    return dt.date.fromisoformat(text)


def _blank(today_s, classification, code, status, note, streak, first, last_ok, unavailable, queued, hidden, resolved):
    row = {
        "last_checked": today_s,
        "last_ok": last_ok,
        "fail_streak": int(streak),
        "first_failed": first,
        "last_status": status,
        "last_code": code,
        "last_note": note,
        "classification": classification,
        "unavailable_since": unavailable,
        "email_queued_on": queued,
        "hidden_since": hidden,
        "resolved_on": resolved,
    }
    return {key: row[key] for key in ROW_KEYS}


def apply_check(row, today, classification, code=None, status=None, note=None):
    """Fold one day's result into a health row.

    A same-day rerun replaces today instead of adding another streak day.
    A gap of more than one day resets a temporary streak. Dead still marks
    the tool unavailable on the first day. Three temporary days do too.
    Fourteen days after the queue date, a still-failing unresolved tool is hidden.
    A passing check clears the streak, unavailable, hidden, and resolved_on.
    """
    if classification not in ("ok", "temporary", "dead"):
        raise ValueError(f"bad classification {classification}")
    today = _day(today)
    today_s = today.isoformat()
    prev = dict(row or {})
    same_day = prev.get("last_checked") == today_s
    resolved = prev.get("resolved_on")
    if classification == "ok":
        recovered = bool(prev.get("unavailable_since") or prev.get("hidden_since") or int(prev.get("fail_streak") or 0))
        out = _blank(today_s, "ok", code, status or "ok", note, 0, None, today_s, None, None, None, None)
        return out, {"queue": False, "recovered": recovered, "hidden": False, "classification": "ok"}

    if same_day and prev.get("classification") in FAIL:
        base = max(0, int(prev.get("fail_streak") or 0) - 1)
        prior_first = prev.get("first_failed") if base else None
    elif same_day:
        base = 0
        prior_first = None
    else:
        last = str(prev.get("last_checked") or "")
        if last and prev.get("classification") in FAIL:
            try:
                gap = (today - dt.date.fromisoformat(last)).days
            except ValueError:
                gap = 99
            if gap == 1:
                base = int(prev.get("fail_streak") or 0)
                prior_first = prev.get("first_failed")
            else:
                base = 0
                prior_first = None
        else:
            base = 0
            prior_first = None

    streak = base + 1
    first = today_s if streak == 1 or not prior_first else prior_first
    label = status or note or classification
    unavailable = prev.get("unavailable_since")
    queued_on = prev.get("email_queued_on")
    hidden = prev.get("hidden_since")
    became = False
    queue = False
    if not resolved:
        if classification == "dead" or streak >= UNAVAILABLE_STREAK:
            if not unavailable:
                unavailable = today_s
                became = True
            if not queued_on:
                queued_on = today_s
                queue = True
        if queued_on and unavailable:
            try:
                age = (today - dt.date.fromisoformat(str(queued_on)[:10])).days
            except ValueError:
                age = 0
            if age >= HIDE_AFTER_DAYS and not hidden:
                hidden = today_s
    out = _blank(
        today_s,
        classification,
        code,
        label,
        note,
        streak,
        first,
        prev.get("last_ok"),
        unavailable,
        queued_on,
        hidden,
        resolved,
    )
    return out, {
        "queue": queue,
        "recovered": False,
        "hidden": hidden == today_s and not prev.get("hidden_since"),
        "classification": classification,
        "became_unavailable": became,
    }


def _code_ok(code):
    """One listing URL, using the same live rule as check_mcp_links.ok_code."""
    if not isinstance(code, int):
        return False
    from check_mcp_links import is_down, link_row
    return not is_down(link_row(code))


def _temp_label(code):
    if not isinstance(code, int) or code == 0:
        return "no response"
    return f"HTTP {code}"


def classify(url_code, github_code=None, dns=None, parked=False, tls=False, github_archived=False, github_only=False):
    """Return (classification, reason). Reason is None when the link is ok.

    The primary listing URL decides. A live site stays ok even if GitHub is down.
    GitHub 404 counts as deleted only when that site is not up, or when the
    repo is the only link. 403/429 that the existing checker treats as
    reachable stay ok. A TLS failure is temporary even though the probe stores
    it as 403.
    """
    if dns == "nxdomain":
        return "dead", "DNS lookup failed (NXDOMAIN)"
    if url_code == 410:
        return "dead", "HTTP 410"
    if parked:
        return "dead", "parked or for-sale domain"
    ok = _code_ok(url_code)
    repo_gone = (github_only and url_code == 404) or (not github_only and github_code == 404 and not ok)
    if repo_gone:
        return "dead", "GitHub repo deleted and the site is not reachable"
    if github_archived and not ok:
        return "dead", "GitHub repo archived and the site is not reachable"
    if tls:
        return "temporary", "TLS error"
    if ok:
        return "ok", None
    return "temporary", _temp_label(url_code)


def is_unavailable_row(row):
    if not row or row.get("resolved_on"):
        return False
    return bool(row.get("unavailable_since")) and row.get("classification") != "ok"


def is_hidden_row(row):
    if not row or row.get("resolved_on"):
        return False
    return bool(row.get("hidden_since")) and row.get("classification") != "ok"


def needs_daily(row):
    """Failing or unavailable tools are checked every day. A resolved row is not."""
    if not row or row.get("resolved_on"):
        return False
    if row.get("unavailable_since") or row.get("hidden_since"):
        return True
    return row.get("classification") in FAIL and int(row.get("fail_streak") or 0) > 0


def added_age(tool, today):
    text = str(tool.get("added") or "")[:10]
    try:
        return (today - dt.date.fromisoformat(text)).days
    except ValueError:
        return None


def tier_for(tool, row, today):
    """failing, new, weekly, or None when this tool is not due today."""
    today = _day(today)
    if needs_daily(row):
        return "failing"
    age = added_age(tool, today)
    if age is not None and 0 <= age <= NEW_DAYS:
        return "new"
    if slice_index(tool.get("slug") or "") == today.weekday():
        return "weekly"
    return None


def links_of(tool):
    """Primary listing URL plus a distinct GitHub URL. One probe when they match."""
    url = str(tool.get("url") or tool.get("website") or "").strip()
    gh = str(tool.get("github") or "").strip()
    out = {}
    if url:
        out["url"] = url
    if gh and gh != url:
        out["github"] = gh
    elif gh and not url:
        out["github"] = gh
    return out


def population(tools, kind):
    if kind == "mcp":
        return [x for x in tools if x.get("category") == "MCP servers" and x.get("slug")]
    return [x for x in tools if x.get("category") != "MCP servers" and x.get("slug")]


def select(tools, health, today, mode="tiered"):
    """(tool, tier) for this run. mode 'all' takes every tool that has a link."""
    today = _day(today)
    rows = (health or {}).get("tools") or {}
    chosen = []
    for tool in tools:
        if not links_of(tool):
            continue
        if mode == "all":
            chosen.append((tool, "all"))
            continue
        tier = tier_for(tool, rows.get(tool["slug"]), today)
        if tier:
            chosen.append((tool, tier))
    return chosen


def weekday_name(today):
    return ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")[today.weekday()]


def format_plan(kind, tools, chosen, today):
    counts = Counter(tier for _, tier in chosen)
    linked = sum(1 for tool in tools if links_of(tool))
    total = sum(counts.values())
    return (
        f"{kind}: population {len(tools)}, with links {linked}, "
        f"today {total} (new {counts.get('new', 0)}, failing {counts.get('failing', 0)}, "
        f"weekly {counts.get('weekly', 0)}, all {counts.get('all', 0)})"
    )


def format_header(today):
    today = _day(today)
    return f"link check plan {today.isoformat()} ({weekday_name(today)}, weekday {today.weekday()})"


def empty_health():
    return {"version": 1, "tz": "America/Los_Angeles", "last_run": {}, "tools": {}}


def load(path=None):
    global _CACHE
    target = path or HEALTH_PATH
    if path is None and _CACHE is not None:
        return _CACHE
    try:
        doc = json.loads(Path(target).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        doc = empty_health()
    if not isinstance(doc, dict):
        doc = empty_health()
    doc.setdefault("version", 1)
    doc.setdefault("tz", "America/Los_Angeles")
    doc.setdefault("last_run", {})
    tools = doc.get("tools")
    if not isinstance(tools, dict):
        doc["tools"] = {}
    if path is None:
        _CACHE = doc
    return doc


def reset_cache():
    global _CACHE
    _CACHE = None


def load_queue(path=None):
    target = path or QUEUE_PATH
    try:
        doc = json.loads(Path(target).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return doc if isinstance(doc, list) else []


def _dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = json.dumps(obj, indent=1, ensure_ascii=False) + "\n"
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def save(health, path=None):
    tools = health.get("tools") or {}
    health["tools"] = {key: tools[key] for key in sorted(tools)}
    health["version"] = 1
    health["tz"] = "America/Los_Angeles"
    target = path or HEALTH_PATH
    _dump(target, health)
    if target == HEALTH_PATH:
        global _CACHE
        _CACHE = health
    return target


def save_queue(queue, path=None):
    target = path or QUEUE_PATH
    _dump(target, list(queue))
    return target


def archived_slugs(path=None):
    target = path or GITHUB_PATH
    try:
        data = json.loads(Path(target).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(data, dict):
        return set()
    return {slug for slug, row in data.items() if isinstance(row, dict) and row.get("archived") is True}


def tool_row(slug, health=None):
    doc = health if health is not None else load()
    row = (doc.get("tools") or {}).get(slug)
    return row if isinstance(row, dict) else None


def hidden_slugs(health=None):
    doc = health if health is not None else load()
    return {slug for slug, row in (doc.get("tools") or {}).items() if is_hidden_row(row)}


def is_hidden_slug(slug, health=None):
    return is_hidden_row(tool_row(slug, health))


def is_unavailable_slug(slug, health=None):
    return is_unavailable_row(tool_row(slug, health))


def checked_day(tool, health=None):
    """Per-tool Links checked date. Falls back to tools.json verified."""
    row = tool_row(tool.get("slug"), health)
    if row and row.get("last_checked"):
        return str(row["last_checked"])[:10]
    return str(tool.get("verified") or "")


def maker_email(tool):
    for key in ("maker_email", "email", "contact_email", "submitter_email"):
        value = str(tool.get(key) or "").strip()
        if "@" in value and " " not in value:
            return value
    return None


def queue_entry(tool, row, reason):
    return {
        "slug": tool.get("slug"),
        "name": tool.get("name") or tool.get("slug"),
        "email": maker_email(tool),
        "reason": reason or (row or {}).get("last_status") or (row or {}).get("classification"),
        "first_failed": (row or {}).get("first_failed"),
        "queued_on": (row or {}).get("email_queued_on"),
    }


def append_unique(queue, entry):
    for item in queue:
        if item.get("slug") == entry.get("slug") and item.get("queued_on") == entry.get("queued_on"):
            return False
    queue.append(entry)
    return True


def observation(parts, archived, slug):
    """parts maps 'url' and maybe 'github' to inspect_link dicts."""
    url = parts.get("url")
    gh = parts.get("github")
    github_only = url is None and gh is not None
    primary = gh if github_only else url
    if not primary:
        return None
    return {
        "url_code": primary.get("code"),
        "github_code": None if github_only else (gh.get("code") if gh else None),
        "dns": primary.get("dns"),
        "parked": bool(primary.get("parked")),
        "tls": bool(primary.get("tls")),
        "note": primary.get("note"),
        "github_archived": slug in archived,
        "github_only": github_only,
    }


def record_one(health, tool, obs, today):
    classification, reason = classify(
        obs.get("url_code"),
        obs.get("github_code"),
        dns=obs.get("dns"),
        parked=obs.get("parked"),
        tls=obs.get("tls"),
        github_archived=obs.get("github_archived"),
        github_only=obs.get("github_only"),
    )
    note = reason or obs.get("note")
    status = reason or ("ok" if classification == "ok" else _temp_label(obs.get("url_code")))
    if classification == "ok" and obs.get("github_code") == 404:
        note = "github_404"
        status = "ok"
    current = (health.setdefault("tools", {})).get(tool["slug"]) or {}
    row, events = apply_check(current, today, classification, code=obs.get("url_code"), status=status, note=note)
    health["tools"][tool["slug"]] = row
    events["reason"] = reason
    events["row"] = row
    events["classification"] = classification
    return events


def apply_observations(health, by_slug, tools_by_slug, today, kind, tier_counts, queue, update_last_run=True):
    """Update health for the slugs in by_slug. Other rows stay. Returns a Counter."""
    results = Counter()
    for slug, obs in by_slug.items():
        tool = tools_by_slug[slug]
        events = record_one(health, tool, obs, today)
        results[events["classification"]] += 1
        if events["queue"]:
            append_unique(queue, queue_entry(tool, events["row"], events["reason"]))
    if update_last_run:
        run = health.setdefault("last_run", {})
        run["date"] = _day(today).isoformat()
        run[kind] = {
            "date": _day(today).isoformat(),
            "checked_at": pt_stamp(),
            "new": int(tier_counts.get("new", 0)),
            "failing": int(tier_counts.get("failing", 0)),
            "weekly": int(tier_counts.get("weekly", 0)),
            "ok": int(results.get("ok", 0)),
            "temporary": int(results.get("temporary", 0)),
            "dead": int(results.get("dead", 0)),
        }
    return results


def dashboard_summary(health=None, queue=None, today=None):
    today = _day(today or pt_today())
    health = health if health is not None else load()
    if queue is None:
        queue = load_queue()
    counts = {"ok": 0, "temporary": 0, "dead": 0}
    hidden = 0
    unavailable = []
    for slug in sorted((health.get("tools") or {})):
        row = health["tools"][slug]
        kind = row.get("classification")
        if kind in counts:
            counts[kind] += 1
        if is_hidden_row(row):
            hidden += 1
        if is_unavailable_row(row):
            unavailable.append({
                "slug": slug,
                "fail_streak": int(row.get("fail_streak") or 0),
                "unavailable_since": row.get("unavailable_since"),
                "classification": kind,
                "last_status": row.get("last_status"),
            })
    checked = {"new": 0, "failing": 0, "weekly": 0}
    run = health.get("last_run") or {}
    for kind in KINDS:
        block = run.get(kind) or {}
        if block.get("date") == today.isoformat():
            for key in checked:
                checked[key] += int(block.get(key) or 0)
    return {
        "checked_today": checked,
        "classification": counts,
        "unavailable": len(unavailable),
        "hidden": hidden,
        "email_queue": len(queue or []),
        "unavailable_tools": unavailable,
    }


def _esc(value):
    return (str(value if value is not None else "")
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def dashboard_html(summary):
    """Link health block for the status page. Stable when every count is zero."""
    checked = summary["checked_today"]
    counts = summary["classification"]
    parts = [
        '<section id="link-health" class="sheet" style="margin:18px 0;text-align:left">',
        '<h2 style="text-align:left">Link health</h2>',
        (
            f'<p>Checked today by tier: new {checked["new"]}, failing {checked["failing"]}, '
            f'weekly {checked["weekly"]}.</p>'
        ),
        (
            f'<p>Classifications on file: ok {counts["ok"]}, temporary {counts["temporary"]}, '
            f'dead {counts["dead"]}. Unavailable {summary["unavailable"]}. '
            f'Hidden {summary["hidden"]}. Maker email queue {summary["email_queue"]}.</p>'
        ),
    ]
    rows = summary.get("unavailable_tools") or []
    if not rows:
        parts.append('<p class="muted">No tools are currently unavailable.</p>')
    else:
        body = []
        for item in rows:
            slug = _esc(item.get("slug"))
            body.append(
                "<tr>"
                f'<td><a href="../../tools/{slug}.html">{slug}</a></td>'
                f'<td>{int(item.get("fail_streak") or 0)}</td>'
                f'<td>{_esc(item.get("unavailable_since"))}</td>'
                f'<td>{_esc(item.get("classification"))}</td>'
                f'<td>{_esc(item.get("last_status"))}</td>'
                "</tr>"
            )
        parts.append(
            '<div class="cmpscroll" tabindex="0" role="region" aria-label="Unavailable tools">'
            '<table class="st-table"><thead><tr><th>Tool</th><th>Streak</th>'
            "<th>Unavailable since</th><th>Class</th><th>Last status</th></tr></thead><tbody>"
            + "".join(body)
            + "</tbody></table></div>"
        )
    parts.append(
        '<p class="muted">Dead signals are marked unavailable the day they are seen. '
        "Timeouts, server errors, bot blocks that still count as failures, and a plain 404 "
        "wait for 3 failed checks on 3 consecutive days. The maker email is queued here and "
        "is not sent by this check. Fourteen days after that queue date, a listing that is "
        "still failing leaves the directory, category pages, search, and the sitemap. "
        "The tool page stays, with a noindex notice. A passing check clears the streak.</p>"
    )
    parts.append("</section>")
    return "".join(parts)


def unavailable_badge():
    return '<span class="b warn" title="The latest link check could not open this listing.">May be unavailable</span>'
