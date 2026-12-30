#!/usr/bin/env python3
"""Pacific-day Cloudflare visit windows for the morning feed refresh."""
import json
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refresh_cloudflare_visits as r


def days_ending(end, n, visits):
    rows = []
    end_ord = date.fromisoformat(end).toordinal()
    for i in range(n - 1, -1, -1):
        rows.append({"date": date.fromordinal(end_ord - i).isoformat(), "visits": visits[n - 1 - i]})
    return rows


def load_rows(rows):
    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    try:
        json.dump(rows, open(path, "w"))
        return r.load_days(path)
    finally:
        os.remove(path)


def test_feed_uses_full_pacific_windows():
    visits = [100 + i for i in range(30)]
    feed = r.build_feed(load_rows(days_ending("2026-12-29", 30, visits)), "2026-12-29")
    assert feed["as_of"] == "2026-12-29"
    assert feed["daily"] == visits[-1]
    assert feed["visits_7d_total"] == sum(visits[-7:])
    assert feed["visits_30d"] == sum(visits)
    assert feed["window_7d"] == "2026-12-23 to 2026-12-29"
    assert feed["window_30d"] == "2026-11-30 to 2026-12-29"


def test_missing_day_fails():
    rows = [row for row in days_ending("2026-12-29", 30, [10] * 30) if row["date"] != "2026-12-25"]
    try:
        r.build_feed(load_rows(rows), "2026-12-29")
        raise AssertionError("missing day must fail")
    except RuntimeError as exc:
        assert "2026-12-25" in str(exc)


def test_stale_feed_without_token_fails():
    with tempfile.TemporaryDirectory() as tmp:
        feed = os.path.join(tmp, "sponsor-visits.json")
        json.dump({"visits_7d_total": 4090, "days": 7, "as_of": "2026-12-28", "daily": 534}, open(feed, "w"))
        old = os.environ.get("SPONSOR_VISITS_FEED")
        old_token = os.environ.pop("CLOUDFLARE_API_TOKEN", None)
        old_cf = os.environ.pop("CF_API_TOKEN", None)
        os.environ["SPONSOR_VISITS_FEED"] = feed
        try:
            try:
                r.refresh(today=date(2026, 12, 30), require_fresh=True)
                raise AssertionError("stale feed must fail without a token")
            except RuntimeError as exc:
                assert "2026-12-28" in str(exc) and "2026-12-29" in str(exc)
            kept = r.refresh(today=date(2026, 12, 29), require_fresh=True)
            assert kept["action"] == "kept"
        finally:
            if old is None:
                os.environ.pop("SPONSOR_VISITS_FEED", None)
            else:
                os.environ["SPONSOR_VISITS_FEED"] = old
            if old_token is not None:
                os.environ["CLOUDFLARE_API_TOKEN"] = old_token
            if old_cf is not None:
                os.environ["CF_API_TOKEN"] = old_cf


def test_from_days_writes_repo_feed():
    rows = days_ending("2026-12-29", 30, [20] * 30)
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "days.json")
        json.dump(rows, open(src, "w"))
        old_repo = r.REPO_FEED
        old_ws = r.WORKSPACE_FEED
        r.REPO_FEED = os.path.join(tmp, "repo-feed.json")
        r.WORKSPACE_FEED = os.path.join(tmp, "missing-dir", "sponsor-visits.json")
        try:
            result = r.refresh(today=date(2026, 12, 30), from_days=src)
            written = json.load(open(r.REPO_FEED))
            assert result["action"] == "wrote"
            assert written["as_of"] == "2026-12-29"
            assert written["daily"] == 20
            assert written["visits_7d_total"] == 140
            assert written["visits_30d"] == 600
        finally:
            r.REPO_FEED = old_repo
            r.WORKSPACE_FEED = old_ws


if __name__ == "__main__":
    test_feed_uses_full_pacific_windows()
    test_missing_day_fails()
    test_stale_feed_without_token_fails()
    test_from_days_writes_repo_feed()
    print("test_refresh_cloudflare_visits OK")
