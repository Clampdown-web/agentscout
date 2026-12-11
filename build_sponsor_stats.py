"""Daily refresh of the numbers in the sponsor.html stats bar (TASK-26, Dec 5 2026).

sponsor.html is hand-written (TASK-24) and build_sponsor.build() returns early so the nightly build never
regenerates it. This module is the one exception: it rewrites ONLY the five boxes marked
<div class="metric" data-stat="visits|followers|tools|mcp|pages"> and the date in <span data-stat="asof">.
Nothing else in the file is read or changed. A page without those markers is left alone.

Sources (a stat whose source is missing or unreadable keeps its last value and its last date; nothing is estimated):
  visits     box feed /workspace/data/sponsor-visits.json (Cloudflare Web Analytics 7-day visit total, written by
             scripts/sponsor_stats.py --visits-7d N). Not fetched by the build: there is no Cloudflare token on the box.
  followers  X counts for @clampdown19 + @AgentScoutHQ from /workspace/data/30-day-sprint-tracker.json (written each
             morning by scripts/sync_x_followers.py), else data/site_counts.json; only when newer than the stored value.
  tools      len(tools.json) and the /tools/*.html URLs in sitemap.xml, counted at build time.
  mcp        tools.json MCP category count; "live" and its date from the daily link check (status.json, written by build_status from data/mcp_link_status.json).
  pages      <loc> count in sitemap.xml.
The last values and dates are kept in sponsor_page_stats.json."""
import json, os, re
from datetime import datetime
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
STATE = "sponsor_page_stats.json"
PAGE = "sponsor.html"
FEED = os.environ.get("SPONSOR_VISITS_FEED", "/workspace/data/sponsor-visits.json")
TRACKERS = ("/workspace/data/30-day-sprint-tracker.json", "data/30-day-sprint-tracker.json")


def _read(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}


def _pos(v):
    try:
        v = int(v)
    except Exception:
        return None
    return v if v > 0 else None


def _dt(s):
    try:
        d = datetime.fromisoformat(str(s))
    except Exception:
        return None
    return d.astimezone(PT) if d.tzinfo else d.replace(tzinfo=PT)


def _day(d):
    return d.strftime("%b %-d, %Y")


def _day_iso(s):
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").strftime("%b %-d, %Y")
    except Exception:
        return ""


def _time(d):
    return f'{_day(d)}, {d.strftime("%-I:%M %p")} PT'


def _sitemap():
    try:
        import build_extras as _X
        locs = [u for u, _ in _X.sitemap_read_union()]
    except Exception:
        try:  # build_extras needs the repo root as cwd; fall back to a plain <urlset> sitemap.xml
            text = open("sitemap.xml", encoding="utf-8").read()
            if "<sitemapindex" in text[:2000]:
                return None, None
            locs = re.findall(r"<loc>([^<]+)</loc>", text)
        except Exception:
            return None, None
    return len(locs), sum(1 for x in locs if re.search(r"/tools/[^/]+\.html$", x))


def _followers(state):
    best = None
    for p in TRACKERS:
        cur = (_read(p).get("current") or {}) if os.path.exists(p) else {}
        c, a = _pos(cur.get("clampdown19_followers")), _pos(cur.get("agentscouthq_followers"))
        d = _dt(cur.get("updated_at"))
        if c and a and d and (not best or d > best[2]):
            best = (c, a, d)
    if not best:
        sc = _read("data/site_counts.json")
        f, d = sc.get("followers") or {}, _dt(sc.get("computed_at"))
        c, a = _pos(f.get("clampdown19")), _pos(f.get("agentscouthq"))
        if c and a and d:
            best = (c, a, d)
    old = state.get("followers") or {}
    if best and (not _dt(old.get("as_of")) or best[2] > _dt(old["as_of"])):
        return {"clampdown19": best[0], "agentscouthq": best[1], "as_of": best[2].isoformat(timespec="seconds")}
    return old


def _visits(state):
    old = state.get("visits") or {}
    f = _read(FEED) if os.path.exists(FEED) else {}
    total, days, as_of = _pos(f.get("visits_7d_total")), _pos(f.get("days")) or 7, str(f.get("as_of") or "")[:10]
    if total and re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of) and as_of >= str(old.get("as_of") or ""):
        return {"avg7": round(total / days), "as_of": as_of}
    return old


def _mcp_live(tools, state):
    old = state.get("mcp_live") or {}
    # status.json is written by build_status.apply() earlier in the same build. Importing build_status here would
    # run the post-build pipeline (it does so on import), so read the file.
    cat = _read("status.json").get("catalog") or {}
    live, day = _pos(cat.get("live")), str(cat.get("mcp_last_checked") or "")[:10]
    if live and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and day >= str(old.get("as_of") or ""):
        return {"count": live, "as_of": day}
    return old


def _headline(avg):
    step = 50 if avg >= 100 else 10
    return f"About {avg // step * step:,}"  # round down, never up


def boxes(tools, state):
    """Return ({key: (bold, note)}, asof_text, new_state). A box with no usable data is omitted (left as is)."""
    new = {k: dict(v) for k, v in state.items() if isinstance(v, dict)}
    out = {}
    v = _visits(state)
    new["visits"] = v
    if v.get("avg7") and _day_iso(v.get("as_of")):
        out["visits"] = (_headline(v["avg7"]),
                         f'visits a day (Cloudflare). 7-day average about {v["avg7"]:,}, as of {_day_iso(v["as_of"])}.')
    f = _followers(state)
    new["followers"] = f
    d = _dt(f.get("as_of"))
    if f.get("clampdown19") and f.get("agentscouthq") and d:
        c, a = f["clampdown19"], f["agentscouthq"]
        out["followers"] = (f"{c + a:,}", f"combined X followers: @clampdown19 {c:,} and @AgentScoutHQ {a:,}, as of {_time(d)}.")
    pages, tool_pages = _sitemap()
    if tools:
        n = len(tools)
        if tool_pages:
            out["tools"] = (f"{n:,}", f"tools in the directory ({tool_pages:,} tool pages in the sitemap).")
        mcp = sum(1 for x in tools if x.get("category") == "MCP servers")
        m = _mcp_live(tools, state)
        new["mcp_live"] = m
        if mcp and m.get("count") and _day_iso(m.get("as_of")):
            out["mcp"] = (f"{mcp:,}", f'MCP servers tracked; {m["count"]:,} were live on {_day_iso(m["as_of"])}.')
    if pages:
        out["pages"] = (f"{pages:,}", "pages in the sitemap.")
    return out, (_day_iso(v.get("as_of")) if v.get("avg7") else ""), new


def refresh(tools=None, page=PAGE, state_path=STATE):
    """Rewrite the marked boxes in sponsor.html. Returns True when the page changed."""
    if not os.path.exists(page):
        return False
    s = open(page, encoding="utf-8").read()
    if 'data-stat="visits"' not in s:
        return False
    if tools is None:
        tools = _read("tools.json")
        tools = tools if isinstance(tools, list) else tools.get("tools", [])
    state = _read(state_path)
    out, asof, new = boxes(tools, state)
    s2 = s
    for key, (b, note) in out.items():
        s2 = re.sub(r'(<div class="metric" data-stat="%s">).*?(</div>)' % key,
                    lambda m: f"{m.group(1)}<b>{b}</b><span>{note}</span>{m.group(2)}", s2, count=1, flags=re.S)
    if asof:
        s2 = re.sub(r'(<span data-stat="asof">)[^<]*(</span>)', lambda m: m.group(1) + asof + m.group(2), s2, count=1)
    if new != state:
        os.makedirs(os.path.dirname(state_path) or ".", exist_ok=True)
        open(state_path, "w", encoding="utf-8").write(json.dumps(new, indent=2, sort_keys=True) + "\n")
    if s2 != s:
        open(page, "w", encoding="utf-8").write(s2)
        return True
    return False


if __name__ == "__main__":
    print("changed" if refresh() else "no change")
