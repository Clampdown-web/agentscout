#!/usr/bin/env python3
"""Feed the sponsor-page visits box (Cloudflare Web Analytics). Run by whoever pulls the daily Cloudflare RUM numbers.

  python3 scripts/sponsor_stats.py --visits-7d 2499 [--days 7] [--as-of 2026-12-04]

--visits-7d is the total VISITS (not page views) over the last 7 full days, as Cloudflare Web Analytics reports them.
It writes /workspace/data/sponsor-visits.json (override with $SPONSOR_VISITS_FEED). The next build (build_sponsor_stats.py) turns it into
"About N visits a day, 7-day average about M, as of <date>" on sponsor.html. Without a new feed the page keeps its last value and date.
Followers, tool, MCP and sitemap numbers need no feed (the build reads them itself)."""
import argparse, json, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo

ap = argparse.ArgumentParser()
ap.add_argument("--visits-7d", type=int, required=True, help="total Cloudflare visits over the window")
ap.add_argument("--days", type=int, default=7)
ap.add_argument("--as-of", default=datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d"))
a = ap.parse_args()
if a.visits_7d <= 0 or a.days <= 0:
    sys.exit("visits and days must be positive; nothing written")
datetime.strptime(a.as_of, "%Y-%m-%d")
p = os.environ.get("SPONSOR_VISITS_FEED", "/workspace/data/sponsor-visits.json")
json.dump({"visits_7d_total": a.visits_7d, "days": a.days, "as_of": a.as_of, "source": "Cloudflare Web Analytics"}, open(p, "w"), indent=2)
print("wrote", p)
