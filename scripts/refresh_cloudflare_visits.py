#!/usr/bin/env python3
"""Refresh the Cloudflare visits feed for the morning pipeline.

The 4 AM routine must write yesterday's finished full Pacific day into
data/sponsor-visits.json (and the workspace copy when that directory exists).
A missed pull leaves as_of behind, and check_visits_guard(require_fresh=True)
then blocks every rebuild, including the daily MCP probe pull request.

  python3 scripts/refresh_cloudflare_visits.py
  python3 scripts/refresh_cloudflare_visits.py --from-days data/cloudflare-visit-days.json

With CLOUDFLARE_API_TOKEN or CF_API_TOKEN, the script queries Web Analytics
for each full Pacific day and writes the feed. Without a token it keeps a
feed that is already current and fails loudly when the feed is stale.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_FEED = os.path.join(ROOT, "data", "sponsor-visits.json")
WORKSPACE_FEED = "/workspace/data/sponsor-visits.json"
ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "c37286e99ee3a28bf7d544b95c948610")
SITE_TAG = os.environ.get("CLOUDFLARE_WEB_ANALYTICS_SITE", "79a4592befcd4ff688a2d2b722e0c27c")
GRAPHQL = "https://api.cloudflare.com/client/v4/graphql"


def yesterday_pt(today=None):
    day = today or datetime.now(PT).date()
    return day - timedelta(days=1)


def feed_as_of(path):
    try:
        return str(json.load(open(path, encoding="utf-8")).get("as_of") or "")[:10]
    except Exception:
        return ""


def resolved_feed():
    override = os.environ.get("SPONSOR_VISITS_FEED")
    if override:
        return override
    if os.path.exists(WORKSPACE_FEED):
        return WORKSPACE_FEED
    return REPO_FEED


def token():
    return (os.environ.get("CLOUDFLARE_API_TOKEN") or os.environ.get("CF_API_TOKEN") or "").strip()


def pacific_bounds(day):
    start = datetime(day.year, day.month, day.day, tzinfo=PT)
    end = start + timedelta(days=1)
    return start.astimezone(ZoneInfo("UTC")), end.astimezone(ZoneInfo("UTC"))


def graphql_day(day, auth):
    start, end = pacific_bounds(day)
    query = """
    query($account: String!, $site: String!, $from: Time!, $to: Time!) {
      viewer {
        accounts(filter: { accountTag: $account }) {
          rumPageloadEventsAdaptiveGroups(
            filter: { siteTag: $site, datetime_geq: $from, datetime_lt: $to }
            limit: 10
          ) { count sum { visits } }
        }
      }
    }
    """
    body = json.dumps({
        "query": query,
        "variables": {
            "account": ACCOUNT_ID,
            "site": SITE_TAG,
            "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }).encode()
    req = urllib.request.Request(
        GRAPHQL,
        data=body,
        headers={"Authorization": "Bearer " + auth, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise RuntimeError("Cloudflare GraphQL error: " + json.dumps(payload["errors"]))
    groups = payload["data"]["viewer"]["accounts"][0]["rumPageloadEventsAdaptiveGroups"]
    row = groups[0] if groups else {"count": 0, "sum": {"visits": 0}}
    visits = int((row.get("sum") or {}).get("visits") or 0)
    pageviews = int(row.get("count") or 0)
    if visits <= 0:
        raise RuntimeError(f"Cloudflare returned no visits for Pacific day {day.isoformat()}")
    return {"date": day.isoformat(), "visits": visits, "pageviews": pageviews}


def load_days(path):
    raw = json.load(open(path, encoding="utf-8"))
    rows = raw["days"] if isinstance(raw, dict) else raw
    out = {}
    for row in rows:
        day = str(row["date"])[:10]
        visits = int(row["visits"])
        if visits <= 0:
            raise RuntimeError(f"day {day} has no visits")
        out[day] = {"date": day, "visits": visits, "pageviews": int(row.get("pageviews") or 0)}
    return out


def window(days, end, n):
    keys = [(end - timedelta(days=i)).isoformat() for i in range(n - 1, -1, -1)]
    missing = [k for k in keys if k not in days]
    if missing:
        raise RuntimeError("missing Pacific visit days: " + ", ".join(missing))
    return keys[0], keys[-1], sum(days[k]["visits"] for k in keys)


def build_feed(days, as_of):
    end = date.fromisoformat(as_of)
    start7, _, total7 = window(days, end, 7)
    start30, _, total30 = window(days, end, 30)
    daily = days[as_of]["visits"]
    return {
        "visits_7d_total": total7,
        "days": 7,
        "as_of": as_of,
        "source": "Cloudflare Web Analytics",
        "daily": daily,
        "visits_30d": total30,
        "window_30d": f"{start30} to {as_of}",
        "window_7d": f"{start7} to {as_of}",
    }


def write_feed(feed):
    paths = [REPO_FEED]
    override = os.environ.get("SPONSOR_VISITS_FEED")
    if override:
        paths.append(override)
    elif os.path.isdir(os.path.dirname(WORKSPACE_FEED)):
        paths.append(WORKSPACE_FEED)
    text = json.dumps(feed, indent=2) + "\n"
    written = []
    for path in paths:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        written.append(path)
    return written


def pull_days(as_of, auth):
    end = date.fromisoformat(as_of)
    days = {}
    for i in range(29, -1, -1):
        day = end - timedelta(days=i)
        days[day.isoformat()] = graphql_day(day, auth)
    return days


def refresh(today=None, from_days=None, require_fresh=True):
    as_of = yesterday_pt(today).isoformat()
    current = feed_as_of(resolved_feed()) or feed_as_of(REPO_FEED)
    if from_days:
        days = load_days(from_days)
        feed = build_feed(days, as_of)
        written = write_feed(feed)
        return {"action": "wrote", "feed": feed, "paths": written}
    auth = token()
    if auth:
        days = pull_days(as_of, auth)
        feed = build_feed(days, as_of)
        written = write_feed(feed)
        return {"action": "pulled", "feed": feed, "paths": written}
    if current >= as_of:
        return {"action": "kept", "as_of": current, "needed": as_of}
    if require_fresh:
        raise RuntimeError(
            f"visits feed as_of {current or 'missing'} is older than yesterday {as_of} Pacific; "
            "set CLOUDFLARE_API_TOKEN or pass --from-days with the Cloudflare pull"
        )
    return {"action": "stale", "as_of": current, "needed": as_of}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-days", help="JSON list of {date, visits} Pacific-day Cloudflare totals")
    ap.add_argument("--today", help="Pacific date override, YYYY-MM-DD")
    ap.add_argument("--allow-stale", action="store_true")
    args = ap.parse_args(argv)
    today = date.fromisoformat(args.today) if args.today else None
    try:
        result = refresh(today=today, from_days=args.from_days, require_fresh=not args.allow_stale)
    except (RuntimeError, urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
        print("visits refresh failed:", exc, file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
