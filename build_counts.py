"""Single source for sitewide counts. Run before the other builders, then again after sitemap.xml.

Writes data/site_counts.json. api/metrics.json and data/site_metrics.json are derived from it
(metrics also keeps analytics). Bot templates come from the rows build_bot_templates puts on
/bot-templates/, not from a frozen sum of the source files.
"""
import glob, json, os, re
from datetime import datetime
import pacific

PATH = "data/site_counts.json"
METRICS = "api/metrics.json"
SITE_METRICS = "data/site_metrics.json"


def _now():
    return pacific.now()


def load_tools(path="tools.json"):
    if not os.path.exists(path):
        return []
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("tools") or []
    return data


def free_items(tools):
    import build_extras
    return build_extras.free_tool_items(tools)


def sitemap_count(path="sitemap.xml"):
    if not os.path.exists(path):
        return 0
    import build_extras as _X
    return len(_X.sitemap_read_union())


def bot_template_count():
    import build_bot_templates
    return int(build_bot_templates.live_bot_template_count() or 0)


def _read(path):
    if not os.path.exists(path):
        return {}
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}


def _optional_count(v):
    """Integer metric, or None when the value is missing. Zero is a real count."""
    if isinstance(v, bool) or v is None or v == "":
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _snapshot_gsc_impressions(snap):
    """GSC 7-day impressions from one daily snapshot, or None when the snapshot has none."""
    if not isinstance(snap, dict):
        return None
    nested = None
    gsc = snap.get("gsc")
    if isinstance(gsc, dict):
        week = gsc.get("7d")
        if isinstance(week, dict):
            nested = week.get("impressions")
    for v in (nested, snap.get("gsc_impressions_7d"), snap.get("gsc_7d_impressions")):
        n = _optional_count(v)
        if n is not None:
            return n
    return None


def fresh_gsc_impressions_7d(cur=None, snap=None):
    """GSC 7-day impressions from the current scoreboard or daily snapshot.

    A missing figure stays missing. The last published api/metrics.json is
    never reused, so a mid-October total cannot ride forward as if it were new.
    """
    cur = cur or {}
    snap = snap or {}
    for v in (cur.get("gsc_impressions_7d"), cur.get("gsc_7d_impressions")):
        n = _optional_count(v)
        if n is not None:
            return n
    return _snapshot_gsc_impressions(snap)


def _ts(v):
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except Exception:
        return None
    return d if d.tzinfo else d.replace(tzinfo=pacific.now().tzinfo)


def _repo_tracker_fetched_after(when):
    rc = _read("data/30-day-sprint-tracker.json").get("current") or {}
    f = _ts(rc.get("x_followers_fetched_at") or rc.get("updated_at") or "")
    if not (f and rc.get("clampdown19_followers") and rc.get("agentscouthq_followers") is not None):
        return False
    w = _ts(when)
    return w is None or f > w


def followers():
    """X follower totals. A scoreboard row fetched today wins. Otherwise keep the last
    published totals. Do not lift them with a hardcoded floor."""
    prev = _read(METRICS)
    old = (_read(PATH).get("followers") or {})
    clamp = int(old.get("clampdown19") or prev.get("x_clampdown19_followers") or 0)
    scout = int(old.get("agentscouthq") or prev.get("x_agentscouthq_followers") or 0)
    sb = {}
    today = _now().strftime("%Y-%m-%d")
    # A row fetched today wins, even when an earlier path is an older snapshot.
    # The first readable file stays the fallback when none of them were fetched today.
    for p in (
        "/workspace/data/30-day-sprint-tracker.json",
        "/workspace/data/growth-sprint-30d.json",
        "/workspace/data/30-day-growth-scoreboard.json",
        "data/30-day-growth-scoreboard.json",
        "data/30-day-sprint-tracker.json",
    ):
        if not os.path.exists(p):
            continue
        candidate = _read(p)
        if not candidate:
            continue
        cur_try = candidate.get("current") or {}
        fetched_try = str(cur_try.get("x_followers_fetched_at") or cur_try.get("updated_at") or "")[:10]
        fresh = (
            fetched_try == today
            and cur_try.get("clampdown19_followers")
            and cur_try.get("agentscouthq_followers") is not None
        )
        if fresh:
            sb = candidate
            break
        if not sb:
            sb = candidate
    snap = {}
    for p in sorted(glob.glob("/workspace/notes/daily-traffic/*-snapshot.json"), reverse=True):
        snap = _read(p)
        if snap:
            break
    cur = sb.get("current") or {}
    fetched = str(cur.get("x_followers_fetched_at") or cur.get("updated_at") or "")[:10]
    if fetched == today and cur.get("clampdown19_followers") and cur.get("agentscouthq_followers") is not None:
        clamp = int(cur["clampdown19_followers"])
        scout = int(cur["agentscouthq_followers"])
    elif _repo_tracker_fetched_after(str((_read(PATH) or {}).get("computed_at") or "")):
        # CG-211 follow-up: the repo tracker copy (committed by the morning build) is newer than the saved counts.
        rc = _read("data/30-day-sprint-tracker.json").get("current") or {}
        clamp = int(rc["clampdown19_followers"])
        scout = int(rc.get("agentscouthq_followers") or 0)
    elif not clamp:
        clamp = int(snap.get("x", {}).get("clampdown19", {}).get("followers") or 0)
        scout = int(snap.get("x", {}).get("agentscouthq", {}).get("followers") or scout or 0)
    return {"clampdown19": clamp, "agentscouthq": scout, "combined": clamp + scout}


def analytics():
    """Pageviews and Search Console impressions from the newest snapshot.
    The last published api/metrics.json is the fallback for pageviews and
    visitors. GSC 7-day impressions are published only when the current
    scoreboard or daily snapshot has a figure; otherwise the field is null."""
    prev = _read(METRICS)
    sb = {}
    for p in (
        "/workspace/data/30-day-sprint-tracker.json",
        "/workspace/data/growth-sprint-30d.json",
        "/workspace/data/30-day-growth-scoreboard.json",
        "data/30-day-growth-scoreboard.json",
        "data/30-day-sprint-tracker.json",
    ):
        if os.path.exists(p):
            sb = _read(p)
            if sb:
                break
    snap = {}
    for p in sorted(glob.glob("/workspace/notes/daily-traffic/*-snapshot.json"), reverse=True):
        snap = _read(p)
        if snap:
            break
    cur = sb.get("current") or {}

    def pick(*vals, fallback_key, alt_key=None):
        for v in vals:
            if v:
                return int(v)
        for key in (fallback_key, alt_key):
            if key and prev.get(key):
                return int(prev[key])
        return 0

    cf = _read("data/cloudflare_traffic.json")  # CG-211 follow-up: verified Cloudflare page views win when present
    weekly_pv = pick(
        cf.get("pageviews_7d"),
        cur.get("weekly_page_views_tracker_7d"),
        (snap.get("ga4") or {}).get("7d", {}).get("screenPageViews"),
        fallback_key="weekly_page_views",
        alt_key="pageviews_7d",
    )
    pv_30d = pick(
        cf.get("pageviews_30d"),
        (snap.get("ga4") or {}).get("28d", {}).get("screenPageViews"),
        fallback_key="pageviews_30d",
    )
    ga4_7d = pick(
        cur.get("weekly_visitors_ga4_7d"),
        (snap.get("ga4") or {}).get("7d", {}).get("activeUsers"),
        fallback_key="weekly_visitors_ga4",
    )
    users_30d = pick(
        (snap.get("ga4") or {}).get("28d", {}).get("activeUsers"),
        fallback_key="active_users_30d",
    )
    arrivals = pick(cur.get("weekly_external_arrivals_tracker_7d"), fallback_key="weekly_external_arrivals")
    gsc = fresh_gsc_impressions_7d(cur, snap)
    return {
        "pageviews_7d": weekly_pv,
        "weekly_page_views": weekly_pv,
        "pageviews_30d": pv_30d,
        "weekly_visitors_ga4": ga4_7d,
        "weekly_external_arrivals": arrivals,
        "active_users_30d": users_30d,
        "gsc_impressions_7d": gsc,
    }


def _visible_tools(tools):
    """Hidden listings leave the public directory, so published totals skip them."""
    try:
        import sys
        from pathlib import Path
        scripts = str(Path(__file__).resolve().parent / "scripts")
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        import link_health as _lh
        hidden = _lh.hidden_slugs()
    except Exception:
        hidden = set()
    if not hidden:
        return tools
    return [row for row in tools if row.get("slug") not in hidden]


def compute(tools=None, pages=None, bot_templates=None):
    tools = load_tools() if tools is None else tools
    tools = _visible_tools(tools)
    items = free_items(tools)
    free_cats = {x.get("category") for x in items if x.get("category") and x.get("category") != "other"}
    used = {x.get("category") for x in tools if x.get("category") and x.get("category") != "other"}
    mcp = sum(1 for x in tools if x.get("category") == "MCP servers")
    catalog_only = sum(1 for x in tools if x.get("catalog_only"))
    pages = sitemap_count() if pages is None else pages
    if bot_templates is None:
        bot_templates = bot_template_count()
        if not bot_templates:
            bot_templates = int((_read(PATH).get("bot_templates") or 0))
    return {
        "tools": len(tools),
        "catalog_only": catalog_only,
        "free_tools": len(items),
        "free_categories": len(free_cats),
        "mcp_servers": mcp,
        "categories": len(used),
        "pages_sitemap": int(pages or 0),
        "bot_templates": int(bot_templates or 0),
        "followers": followers(),
        "computed_at": _now().isoformat(timespec="seconds"),
    }


def save(counts):
    os.makedirs("data", exist_ok=True)
    open(PATH, "w", encoding="utf-8").write(json.dumps(counts, indent=2) + "\n")
    return counts


def load():
    data = _read(PATH)
    return data or None


def require(tools=None):
    """Return site_counts, recomputing when the visible tool list length has moved."""
    tools = load_tools() if tools is None else tools
    visible = _visible_tools(tools)
    cur = load()
    if not cur or cur.get("tools") != len(visible) or "free_tools" not in cur or "catalog_only" not in cur:
        return write(tools)
    return cur


def thousand_floor(n):
    """Rounded floor for listing pitches: nearest 1,000, so the claim stays true as the catalog grows.

    A total under 1,000 stays exact. A pitch must not say 0+.
    """
    n = int(n or 0)
    floored = (n // 1000) * 1000
    return floored if floored else n


def pitch_tools_label(n):
    return f"{thousand_floor(n):,}+ AI agent tools"


def pitch_mcp_label(n):
    return f"{thousand_floor(n):,}+ MCP servers"


def pitch_pages_floor(n):
    """Sitemap page pitches use the same thousand floor as the tool and MCP lines."""
    return thousand_floor(n)


def exact_tools_label(n):
    return f"{int(n or 0):,} AI agent tools"


def exact_mcp_label(n):
    return f"{int(n or 0):,} MCP servers"


def exact_pages(n):
    return int(n or 0)


def hundred_floor(n):
    """Floor used in homepage headlines: 6,007 -> 6,000+, 3,206 -> 3,200+.

    A total under 100 stays exact. A headline must not say 0+.
    """
    n = int(n or 0)
    floored = (n // 100) * 100
    return floored if floored else n


def headline_tools_label(n):
    return f"{hundred_floor(n):,}+ AI agent tools"


def headline_mcp_label(n):
    return f"{hundred_floor(n):,}+ MCP servers"


def indexable_tool_pages(path="sitemap.xml"):
    """Tool URLs in sitemap.xml — the listings with full, indexable review pages."""
    if not os.path.exists(path):
        return 0
    import build_extras as _X
    return sum(1 for u, _ in _X.sitemap_read_union() if re.search(r"/tools/[^/<]+\.html$", u))


def metrics_catalog():
    """Directory totals for sentences baked into HTML.

    site_counts.json is written before pages render. api/metrics.json can still
    hold the previous catalog until refresh_pages(), so the baked sentence reads
    the live count file and only the display date from metrics.
    """
    m = _read(METRICS)
    counted = require()
    tools = int(counted.get("tools") or 0) or int(m.get("tools_count") or 0)
    mcp = int(counted.get("mcp_servers") or 0) or int(m.get("mcp_servers_count") or m.get("mcp_count") or 0)
    updated = str(m.get("updated") or "")
    display = str(m.get("updated_display") or updated)
    return {"tools": tools, "mcp": mcp, "updated": updated, "updated_display": display}


def write(tools=None):
    counts = compute(tools)
    save(counts)
    mirror_site_metrics(counts)
    patch_origin_sentence(counts)
    return counts


def set_bot_templates(n):
    """Called by build_bot_templates after it counts the rows it rendered."""
    counts = load() or compute()
    counts["bot_templates"] = int(n)
    counts["computed_at"] = _now().isoformat(timespec="seconds")
    save(counts)
    mirror_site_metrics(counts)
    return counts


def refresh_pages():
    """Second pass: sitemap.xml is final, so the page count can be rewritten."""
    counts = load() or write()
    pages = sitemap_count()
    if pages:
        counts["pages_sitemap"] = pages
    bt = bot_template_count()
    if bt:
        counts["bot_templates"] = bt
    counts["computed_at"] = _now().isoformat(timespec="seconds")
    save(counts)
    mirror_site_metrics(counts)
    sync_metrics_counts(counts)
    patch_origin_sentence(counts)
    return counts


def sync_metrics_counts(counts):
    """Keep api/metrics.json catalog fields aligned. Analytics stay as published."""
    m = _read(METRICS)
    if not m:
        return
    fol = counts.get("followers") or {}
    m["tools_count"] = counts["tools"]
    m["mcp_servers_count"] = counts["mcp_servers"]
    m["categories_count"] = counts["categories"]
    m["indexed_pages_count"] = counts["pages_sitemap"]
    m["pages_count"] = counts["pages_sitemap"]
    m["mcp_count"] = counts["mcp_servers"]
    if fol.get("clampdown19"):
        m["x_clampdown19_followers"] = fol["clampdown19"]
        m["x_agentscouthq_followers"] = fol["agentscouthq"]
        m["x_combined_followers"] = fol["combined"]
    os.makedirs("api", exist_ok=True)
    open(METRICS, "w", encoding="utf-8").write(json.dumps(m, indent=2) + "\n")


def mirror_site_metrics(counts, metrics=None):
    """data/site_metrics.json is a mirror, not a source. Catalog numbers come from site_counts."""
    metrics = metrics or _read(METRICS)
    a = analytics()
    fol = counts.get("followers") or {}
    pt = _now()
    doc = {
        "tools_count": counts["tools"],
        "mcp_servers_count": counts["mcp_servers"],
        "categories_count": counts["categories"],
        "bot_templates_count": counts["bot_templates"],
        "indexed_pages_count": counts["pages_sitemap"],
        "pages_count": counts["pages_sitemap"],
        "mcp_count": counts["mcp_servers"],
        "free_tools_count": counts["free_tools"],
        "catalog_only_count": counts.get("catalog_only") or 0,
        "free_categories_count": counts["free_categories"],
        "pageviews_7d": int(metrics.get("pageviews_7d") or a["pageviews_7d"] or 0),
        "x_clampdown19_followers": int(fol.get("clampdown19") or 0),
        "x_agentscouthq_followers": int(fol.get("agentscouthq") or 0),
        "x_combined_followers": int(fol.get("combined") or 0),
        "pageviews_30d": int(metrics.get("pageviews_30d") or a["pageviews_30d"] or 0),
        "weekly_page_views": int(metrics.get("weekly_page_views") or a["weekly_page_views"] or 0),
        "gsc_7d_impressions": _optional_count(a.get("gsc_impressions_7d")),
        "gsc_impressions_7d": _optional_count(a.get("gsc_impressions_7d")),
        "updated_at": pt.isoformat(timespec="seconds"),
        "updated_display": pt.strftime("%b %-d, %Y"),
        "source": PATH,
    }
    os.makedirs("data", exist_ok=True)
    open(SITE_METRICS, "w", encoding="utf-8").write(json.dumps(doc, indent=2) + "\n")


def patch_origin_sentence(counts):
    """how-it-started.html states the current catalog. Dated October news pages are left alone."""
    path = "how-it-started.html"
    if not os.path.exists(path):
        return
    fol = counts.get("followers") or {}
    display = _now().strftime("%b %-d, %Y")
    m = _read(METRICS)
    if m.get("updated_display"):
        display = m["updated_display"]
    sentence = (
        f"As of {display}, this site lists {counts['tools']:,} tools, including {counts['mcp_servers']:,} MCP servers, "
        f"and {counts['bot_templates']:,} templates. Combined followers of @clampdown19 and @AgentScoutHQ: {fol.get('combined', 0):,}."
    )
    text = open(path, encoding="utf-8").read()
    new, n = re.subn(
        r"As of [^.<]{0,40}, this site lists [\d,]+ tools, including [\d,]+ MCP servers, and [\d,]+ templates\. Combined followers of @clampdown19 and @AgentScoutHQ: [\d,]+\.",
        sentence,
        text,
        count=1,
    )
    if n and new != text:
        open(path, "w", encoding="utf-8").write(new)


def signature():
    c = load() or {}
    return [c.get(k) for k in ("tools", "free_tools", "mcp_servers", "categories", "pages_sitemap", "bot_templates")]


def main():
    counts = write()
    print(
        "site_counts:",
        f"tools={counts['tools']}",
        f"free={counts['free_tools']}",
        f"free_cats={counts['free_categories']}",
        f"mcp={counts['mcp_servers']}",
        f"categories={counts['categories']}",
        f"pages={counts['pages_sitemap']}",
        f"templates={counts['bot_templates']}",
        f"followers={counts['followers']['combined']}",
    )
    return counts


if __name__ == "__main__":
    main()
