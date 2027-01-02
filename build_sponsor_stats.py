"""Daily refresh of the audience stats saved for the homepage, menu, and submit.html (TASK-26, Dec 5 2026).

sponsor.html is not published. This module still rewrites ONLY the five boxes marked
<div class="metric" data-stat="visits|followers|tools|mcp|pages"> and the date in <span data-stat="asof">
when a page has those markers. A page without those markers is left alone.

Sources (a stat whose source is missing or unreadable keeps its last value and its last date; nothing is estimated):
  visits     the evening daily-traffic notes /workspace/notes/daily-traffic/YYYY-MM-DD.md (Cloudflare Web Analytics,
             written ~9 PM PT), read automatically by the build (CG-211, Dec 11 2026). Each note gives the full
             "yesterday" PT day; the 7 full days before the note's date give the 7-day average. The last good values
             are saved in sponsor_page_stats.json, so a build without /workspace/notes (GitHub Actions CI) keeps them.
             Older manual feed /workspace/data/sponsor-visits.json (scripts/sponsor_stats.py --visits-7d N) is still
             read; whichever source has the newer as-of date wins (on a tie the evening note wins). Since CG-216 the 4 AM
             build routine writes the feed with yesterday's finished full Pacific day from Cloudflare (via its MCP
             connector) plus "daily" and "visits_30d", so the pages show yesterday instead of the day before. No token on the box.
             visits_30d is persisted with its own as-of date (TASK-51); data/cloudflare_traffic.json is only a fallback
             when the saved value is missing or older.
  followers  X counts for @clampdown19 + @AgentScoutHQ from /workspace/data/30-day-sprint-tracker.json (written each
             morning by scripts/sync_x_followers.py), else data/site_counts.json; only when newer than the stored value.
  tools      len(tools.json) and the /tools/*.html URLs in sitemap.xml, counted at build time.
  mcp        tools.json MCP category count; "live" and its date from the daily link check (status.json, written by build_status from data/mcp_link_status.json).
  pages      <loc> count in sitemap.xml.
The last values and dates are kept in sponsor_page_stats.json."""
import glob, json, os, re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
STATE = "sponsor_page_stats.json"
PAGE = "submit.html"
DEFAULT_FEED = "/workspace/data/sponsor-visits.json"
REPO_FEED = "data/sponsor-visits.json"
FEED = os.environ.get("SPONSOR_VISITS_FEED", DEFAULT_FEED)
DAILY_DIR = os.environ.get("SPONSOR_DAILY_TRAFFIC_DIR", "/workspace/notes/daily-traffic")
TRACKERS = ("/workspace/data/30-day-sprint-tracker.json", "data/30-day-sprint-tracker.json")


def _read(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}


def resolved_feed_path():
    """Workspace Cloudflare feed when present; otherwise the committed repo copy.

    CI and a local rebuild have no /workspace/data. Tests override FEED to a temp
    file, so the repo fallback runs only while FEED is still the default path."""
    if os.path.exists(FEED):
        return FEED
    default = os.environ.get("SPONSOR_VISITS_FEED") or DEFAULT_FEED
    if FEED == default and os.path.exists(REPO_FEED):
        return REPO_FEED
    return FEED


def _feed():
    p = resolved_feed_path()
    return _read(p) if os.path.exists(p) else {}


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
        # sync_x_followers.py writes x_followers_fetched_at / as_of, not updated_at.
        d = _dt(cur.get("updated_at") or cur.get("x_followers_fetched_at") or cur.get("as_of"))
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


_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
# A full "yesterday" count in the evening note, in the formats the daily pull has used, e.g.
#   "Yesterday PT: 545 visits"  "Yesterday Dec 3 (full): 689 visits"  "Yesterday (Dec 8 PT): 256 page loads, 190 visits"
_YDAY = re.compile(
    r"Yesterday\b[^\n]*?[:\s]\s*(?:\**\s*[\d,]+\s*\**\s*(?:page\s*views|page\s*loads|PV)\s*,\s*)?\**\s*([\d,]+)\s*\**\s*visits",
    re.I)
_YDAY_DATE = re.compile(r"Yesterday\b[^:\n]*?\b([A-Z][a-z]{2})[a-z]*\.?\s+(\d{1,2})\b")
# A per-day list, e.g. "Daily visits Dec 2-9: 382, 689, ... , 517" (the last value is the note's own partial day).
_SERIES = re.compile(r"Daily visits\s+([A-Z][a-z]{2})[a-z]*\.?\s+(\d{1,2})\s*[-–]\s*(?:[A-Z][a-z]{2}[a-z]*\.?\s+)?(\d{1,2})\s*:\s*([\d,\s]+)", re.I)


def _num(x):
    return _pos(str(x).replace(",", "").strip())


def _daily_full_days(daily_dir=None):
    """{PT day: full-day Cloudflare visits} from the evening notes. Never raises."""
    daily_dir = daily_dir or DAILY_DIR
    full = {}
    try:
        paths = sorted(glob.glob(os.path.join(daily_dir, "????-??-??.md")))
    except Exception:
        return full
    for p in paths:
        try:
            note_day = datetime.strptime(os.path.basename(p)[:10], "%Y-%m-%d").date()
            text = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        m = _YDAY.search(text)
        if m and _num(m.group(1)):
            yday = note_day - timedelta(days=1)
            d = _YDAY_DATE.search(m.group(0))
            if d and _MONTHS.get(d.group(1).lower()):
                try:
                    named = date(note_day.year, _MONTHS[d.group(1).lower()], int(d.group(2)))
                    if named > note_day:  # December note naming a January day cannot happen; a Jan note naming Dec
                        named = date(note_day.year - 1, named.month, named.day)
                    if named != yday:
                        yday = None  # the named day is not the day before the note: do not guess
                except ValueError:
                    yday = None
            if yday:
                full[yday] = _num(m.group(1))  # a later note's "yesterday" is the full day; overrides nothing partial
        s = _SERIES.search(text)
        if s and _MONTHS.get(s.group(1).lower()):
            try:
                start = date(note_day.year, _MONTHS[s.group(1).lower()], int(s.group(2)))
                if start > note_day:
                    start = date(note_day.year - 1, start.month, start.day)
                vals = [_num(v) for v in s.group(3 + 1).split(",") if v.strip()]
                for i, v in enumerate(vals):
                    day = start + timedelta(days=i)
                    if v and day < note_day and day not in full:
                        full[day] = v
            except ValueError:
                pass
    return full


def _from_daily(daily_dir=None):
    """Newest evening note -> {avg7, daily, as_of, note_day} or None. Needs the 7 full days before the note's date."""
    daily_dir = daily_dir or DAILY_DIR
    try:
        notes = sorted(os.path.basename(p)[:10] for p in glob.glob(os.path.join(daily_dir, "????-??-??.md")))
    except Exception:
        return None
    full = _daily_full_days(daily_dir)
    for n in reversed(notes):
        try:
            note_day = datetime.strptime(n, "%Y-%m-%d").date()
        except ValueError:
            continue
        last = note_day - timedelta(days=1)
        window = [last - timedelta(days=i) for i in range(7)]
        if all(d in full for d in window):
            return {"avg7": round(sum(full[d] for d in window) / 7), "daily": full[last],
                    "as_of": last.isoformat(), "note_day": n}
    return None


def _visits_30d_candidates(state, feed=None):
    """(as_of, value) for the 30-day visits total from saved state and the feed, newest last.

    TASK-51: the feed's visits_30d carries the feed as-of date; the saved value carries
    visits_30d_as_of (falling back to the visits as-of for older state). Zero/missing/
    undated values never count, so a bad feed cannot overwrite a good number."""
    old = state.get("visits") or {}
    out = []
    v, a = _pos(old.get("visits_30d")), str(old.get("visits_30d_as_of") or old.get("as_of") or "")[:10]
    if v and re.fullmatch(r"\d{4}-\d{2}-\d{2}", a):
        out.append((a, v))
    f = feed if feed is not None else _feed()
    v, a = _pos(f.get("visits_30d")), str(f.get("as_of") or "")[:10]
    if v and re.fullmatch(r"\d{4}-\d{2}-\d{2}", a):
        out.append((a, v))
    return sorted(out)


def visits_30d(state):
    """Newest 30-day visits total: saved/feed value wins; data/cloudflare_traffic.json
    is only a fallback when it is newer (or nothing saved). None when no usable value."""
    cands = _visits_30d_candidates(state)
    cf = _read("data/cloudflare_traffic.json")
    v, a = _pos(cf.get("visits_30d")), str(cf.get("as_of") or "")[:10]
    if v and re.fullmatch(r"\d{4}-\d{2}-\d{2}", a):
        cands.append((a, v))
    return max(cands)[1] if cands else None


def _visits(state):
    old = state.get("visits") or {}
    best = None  # (as_of, priority, value)
    f = _feed()
    total, days, as_of = _pos(f.get("visits_7d_total")), _pos(f.get("days")) or 7, str(f.get("as_of") or "")[:10]
    if total and re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
        val = {"avg7": round(total / days), "as_of": as_of}
        daily = _pos(f.get("daily"))  # optional full-day visits for the as-of day (4 AM Cloudflare pull, CG-216)
        if daily:
            val["daily"] = daily
        best = (as_of, 0, val)
    d = _from_daily()
    if d and (not best or d["as_of"] >= best[0]):
        best = (d["as_of"], 1, {"avg7": d["avg7"], "daily": d["daily"], "as_of": d["as_of"]})
    val = best[2] if best and best[0] >= str(old.get("as_of") or "") else dict(old)
    # TASK-51: carry the newest 30-day total forward whichever source won the 7-day
    # average, so an evening-note win (no 30-day figure) never drops it.
    cands = _visits_30d_candidates(state, f)
    if cands:
        val["visits_30d_as_of"], val["visits_30d"] = max(cands)
    return val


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
    # Exact 7-day average, same number the homepage hero card and menu drawer show (owner request, Dec 11 2026).
    # Previously rounded down to the nearest 50 (or 10 below 100).
    return f"About {int(avg):,}"


def _sync_asof(state):
    """TASK-53: one synced as-of date for every stat card (home/sponsor/submit): the newest
    stat date in the saved state, so adjacent cards never show clashing Dec 18 vs Dec 19 dates.
    The visits card still names its last full Cloudflare day inside the note."""
    dates = []
    v, f, m = state.get("visits") or {}, state.get("followers") or {}, state.get("mcp_live") or {}
    for raw in (v.get("as_of"), v.get("visits_30d_as_of"), f.get("as_of"), m.get("as_of")):
        d = str(raw or "")[:10]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            dates.append(d)
    return _day_iso(max(dates)) if dates else ""


def boxes(tools, state):
    """Return ({key: (bold, note)}, asof_text, new_state). A box with no usable data is omitted (left as is).
    TASK-53: every note carries the same synced as-of date (_sync_asof) and the visits card
    includes the 30-day total, so home/sponsor/submit amounts and dates match."""
    new = {k: dict(v) for k, v in state.items() if isinstance(v, dict)}
    out = {}
    v = _visits(state)
    new["visits"] = v
    f = _followers(state)
    new["followers"] = f
    pages, tool_pages = _sitemap()
    mcp = m = None
    if tools:
        try:
            import build_counts
            tools = build_counts._visible_tools(tools)
        except Exception:
            pass
        mcp = sum(1 for x in tools if x.get("category") == "MCP servers")
        m = _mcp_live(tools, state)
        new["mcp_live"] = m
    asof = _sync_asof(new)
    suffix = f", as of {asof}." if asof else "."
    if v.get("avg7") and _day_iso(v.get("as_of")):
        yday = f'{v["daily"]:,} visits on {_day_iso(v["as_of"])}; ' if _pos(v.get("daily")) else ""
        v30 = visits_30d({"visits": v})
        total = f'; {v30:,} visits in the last 30 days' if v30 else ""
        # Traffic dates come from the Cloudflare feed's own as_of, not the build day
        # and not the synced date used by the other stat cards.
        traffic_asof = _day_iso(v.get("as_of"))
        traffic_suffix = f", as of {traffic_asof}." if traffic_asof else "."
        out["visits"] = (_headline(v["avg7"]),
                         f'visits a day (Cloudflare). {yday}7-day average about {v["avg7"]:,}{total}{traffic_suffix}')
    d = _dt(f.get("as_of"))
    if f.get("clampdown19") and f.get("agentscouthq") and d:
        c, a = f["clampdown19"], f["agentscouthq"]
        out["followers"] = (f"{c + a:,}", f"combined X followers: @clampdown19 {c:,} and @AgentScoutHQ {a:,}{suffix}")
    if tools:
        n = len(tools)
        if tool_pages:
            out["tools"] = (f"{n:,}", f"tools in the directory ({tool_pages:,} tool pages in the sitemap){suffix}")
        if mcp and m.get("count") and _day_iso(m.get("as_of")):
            out["mcp"] = (f"{mcp:,}", f'MCP servers tracked; {m["count"]:,} were live{suffix}')
    if pages:
        out["pages"] = (f"{pages:,}", f"pages in the sitemap{suffix}")
    return out, asof, new

FAQ_RE = re.compile(
    r"As of [A-Z][a-z]{2} \d{1,2}, \d{4}, Cloudflare shows about [\d,]+ visits a day, with a 7-day average of about [\d,]+\. "
    r"Google Analytics shows fewer people, about 24 to 31 a day\. Combined X followers are [\d,]+, almost all on @clampdown19 "
    r"\([\d,]+\); @AgentScoutHQ has [\d,]+\. That day, almost all visits were direct, and none came from Google\.")
REASON_RE = re.compile(r"At about [\d,]+ visits a day, that is roughly [\d,]+ visits in a week")


def _copy(s, out, asof, state):
    """Sponsor FAQ answer (visible + JSON-LD) and the $99 'why this price' line use the stats-bar numbers."""
    v = out.get("visits")
    if v and asof:
        head = int(v[0].replace("About ", "").replace(",", ""))
        avg = (state.get("visits") or {}).get("avg7")
        f = state.get("followers") or {}
        c, a = _pos(f.get("clampdown19")), _pos(f.get("agentscouthq"))
        if avg and FAQ_RE.search(s):
            fol = ""
            if c and a:
                fol = f" Combined X followers are {c + a:,}, almost all on @clampdown19 ({c:,}); @AgentScoutHQ has {a:,}."
            def faq(m):
                old_fol = re.search(r"Combined X followers are .*?has [\d,]+\.", m.group(0)).group(0)
                return (f"As of {asof}, Cloudflare shows about {head:,} visits a day, with a 7-day average of about {int(avg):,}. "
                        "Google Analytics shows fewer people, about 24 to 31 a day." + (fol or " " + old_fol) +
                        " That day, almost all visits were direct, and none came from Google.")
            s = FAQ_RE.sub(faq, s)
        s = REASON_RE.sub(f"At about {head:,} visits a day, that is roughly {head * 7:,} visits in a week", s)
    return s


def check_visits_guard(state_path=STATE, feed_path=None, today=None, require_fresh=False, require_feed=False):
    """Loud failure (TASK-41/42): stale visits must never publish silently.

    Raises RuntimeError when the feed exists with a valid as-of date newer than the
    saved visits state (write skipped), or when the feed file is newer than the state
    file while its as-of date is ahead of the saved one. With require_fresh (the 4 AM
    morning pipeline), a present feed older than yesterday Pacific also raises: that
    is the failed-Cloudflare-pull case, where the old feed file is never rewritten and
    the newer-than-state check alone passes. No feed is fine (CI) unless require_feed
    or SPONSOR_VISITS_REQUIRE_FEED=1 (set by the 4 AM routine). Returns True when OK."""
    feed_path = feed_path or resolved_feed_path()
    if not os.path.exists(feed_path):
        if require_feed or os.environ.get("SPONSOR_VISITS_REQUIRE_FEED") == "1":
            raise RuntimeError(
                f"visits feed {feed_path} is missing; refusing to keep stale stats "
                "(Cloudflare pull did not write the feed)")
        return True
    f = _read(feed_path)
    feed_as_of = str(f.get("as_of") or "")[:10]
    if not (_pos(f.get("visits_7d_total")) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", feed_as_of)):
        raise RuntimeError(f"visits feed {feed_path} is present but unreadable/invalid; refusing to keep stale stats")
    state_as_of = str((_read(state_path).get("visits") or {}).get("as_of") or "")[:10]
    if require_fresh:
        day = today or datetime.now(PT).date()
        yesterday = (day - timedelta(days=1)).isoformat()
        oldest = (day - timedelta(days=2)).isoformat()
        # Owner, Jan 2 2027: fail when the traffic as_of is older than 2 days.
        # Keep the existing yesterday check so a missed pull still fails the next morning.
        if feed_as_of < oldest:
            raise RuntimeError(
                f"visits feed {feed_path} is stale: as_of {feed_as_of} is older than "
                f"2 days before {day.isoformat()} Pacific; the Cloudflare pull likely failed "
                "(auth error?) and never rewrote the feed - retry the pull, "
                "refusing to publish stale stats")
        if feed_as_of < yesterday:
            raise RuntimeError(
                f"visits feed {feed_path} is stale: as_of {feed_as_of} is older than "
                f"yesterday {yesterday} Pacific; the Cloudflare pull likely failed "
                "(auth error?) and never rewrote the feed - retry the pull, "
                "refusing to publish stale stats")
    if feed_as_of > state_as_of:
        raise RuntimeError(
            f"visits write skipped: feed {feed_path} as_of {feed_as_of} is newer than "
            f"{state_path} visits as_of {state_as_of or 'none'}; stats would stay frozen")
    feed_30d = _pos(f.get("visits_30d"))
    if feed_30d and feed_as_of > str((_read(state_path).get("visits") or {}).get("visits_30d_as_of") or "")[:10]:
        # TASK-51: a newer 30-day total in the feed that never reached the saved state
        # is the stuck-at-14,200 failure; fail loudly instead of publishing it stale.
        if _pos((_read(state_path).get("visits") or {}).get("visits_30d")) != feed_30d:
            raise RuntimeError(
                f"visits_30d write skipped: feed {feed_path} as_of {feed_as_of} has "
                f"visits_30d {feed_30d} not in {state_path}; 30-day stat would stay frozen")
    if os.path.exists(state_path) and os.path.getmtime(feed_path) > os.path.getmtime(state_path) \
            and feed_as_of >= state_as_of and _pos(f.get("daily")):
        # Same-day feed rewritten after the state write with a daily count the state may lack.
        saved_daily = _pos((_read(state_path).get("visits") or {}).get("daily"))
        if saved_daily != _pos(f.get("daily")):
            raise RuntimeError(
                f"visits write skipped: feed {feed_path} is newer than {state_path} "
                f"and its daily count is not in the saved state")
    return True


# Production builds fail when the Cloudflare feed is stale. Tests that freeze
# December fixtures set this False so those dated feeds still exercise the writer.
PERSIST_REQUIRE_FRESH = True


def persist_state(tools=None, state_path=STATE):
    """Write the current visits, followers, and MCP live counts to sponsor_page_stats.json.

    submit.html uses data-submit-stat markers, so the homepage card and
    menu drawer cannot wait for a sponsor-page rewrite before they see new numbers."""
    tools = _tools(tools)
    state = _read(state_path)
    _out, _asof, new = boxes(tools, state)
    if new != state:
        os.makedirs(os.path.dirname(state_path) or ".", exist_ok=True)
        open(state_path, "w", encoding="utf-8").write(json.dumps(new, indent=2, sort_keys=True) + "\n")
    try:
        # require_fresh runs on every normal persist/build, not only the optional
        # morning-pipeline step. SystemExit so build_site.py cannot swallow it.
        check_visits_guard(state_path, require_fresh=PERSIST_REQUIRE_FRESH)
    except RuntimeError as exc:
        raise SystemExit(f"visits guard failed: {exc}") from exc
    return new


def refresh(tools=None, page=PAGE, state_path=STATE):
    """Rewrite the marked boxes in PAGE. Returns True when the page changed.

    Always persists the latest stats first. submit.html has no data-stat markers,
    so the page bytes stay unchanged while the saved state still moves forward."""
    new = persist_state(tools, state_path)
    if not os.path.exists(page):
        return False
    s = open(page, encoding="utf-8").read()
    if 'data-stat="visits"' not in s:
        return False
    tools = _tools(tools)
    out, asof, new = boxes(tools, new)
    s2 = s
    for key, (b, note) in out.items():
        s2 = re.sub(r'(<div class="metric" data-stat="%s">).*?(</div>)' % key,
                    lambda m: f"{m.group(1)}<b>{b}</b><span>{note}</span>{m.group(2)}", s2, count=1, flags=re.S)
    if asof:
        s2 = re.sub(r'(<span data-stat="asof">)[^<]*(</span>)', lambda m: m.group(1) + asof + m.group(2), s2, count=1)
    s2 = _copy(s2, out, asof, new)
    changed = s2 != s
    if changed:
        open(page, "w", encoding="utf-8").write(s2)
    return changed


SUBMIT = "submit.html"
SUBMIT_START = "<!--submit-stats-->"
SUBMIT_END = "<!--/submit-stats-->"
SUBMIT_ANCHOR = "<!--nl:inline-->"  # owner placement: under the intro paragraph, right above the AgentScout Weekly card
_SUBMIT_CSS = ("<style>.submit-stats{margin:14px 0;padding:10px 12px;border:1px solid var(--box-line);border-radius:12px;background:var(--card)}"
               ".submit-stats .metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}"
               ".submit-stats .metric{border:1px solid var(--box-line);border-radius:10px;background:var(--bg);padding:10px 12px;min-width:0}"
               ".submit-stats .metric b{display:block;font-size:17px;line-height:1.2}"
               ".submit-stats .metric span{display:block;color:var(--muted);font-size:12px;margin-top:2px}"
               ".submit-stats .source{color:var(--muted);font-size:12px;margin:8px 0 0}"
               "</style>")
DISCLAIMER = ("Traffic figures are measured via Cloudflare Web Analytics (updated {date}). Most current visits come from direct and "
              "returning traffic as our organic search presence grows; we only report verified traffic numbers and never guarantee "
              "clicks or conversions.")
MENU_RE = re.compile(r'((?:<a class="btn" href="(?:(?:\.\./)+|\./|/)?sponsor\.html">Sponsor</a>|'
                     r'<a class="btn primary" href="(?:(?:\.\./)+|\./|/)?submit\.html">Pricing</a>)</div>'
                     r'(?:<a class="hide" href="(?:(?:\.\./)+|\./|/)?submit\.html">Submit a tool</a>)?)'
                     r'(?:<p class="mcta-stats"[^>]*>[^<]*</p>)?')


def _tools(tools):
    if tools is None:
        tools = _read("tools.json")
        tools = tools if isinstance(tools, list) else tools.get("tools", [])
    return tools


def submit_block(tools, state):
    """Stats block for submit.html: all 5 metric cards, same sources and order (TASK-53)."""
    out, asof, _ = boxes(tools, state)
    cells = []
    for key in ("visits", "followers", "tools", "mcp", "pages"):  # TASK-53: all 5 sponsor cards, same order
        if key in out:
            b, note = out[key]
            cells.append(f'<div class="metric" data-submit-stat="{key}"><b>{b}</b><span>{note}</span></div>')
    if not cells:
        return ""
    src = ""
    visits_asof = _day_iso((state.get("visits") or {}).get("as_of"))
    if visits_asof and "visits" in out:
        src = ('<p class="source">' + DISCLAIMER.format(date=f'<span data-submit-stat="asof">{visits_asof}</span>') + '</p>')
    elif asof and "visits" in out:
        src = ('<p class="source">' + DISCLAIMER.format(date=f'<span data-submit-stat="asof">{asof}</span>') + '</p>')
    return (f'{SUBMIT_START}<aside class="submit-stats" aria-label="AgentScout audience stats">{_SUBMIT_CSS}'
            f'<div class="metrics">{"".join(cells)}</div>{src}</aside>{SUBMIT_END}')


def refresh_submit(tools=None, page=SUBMIT, state_path=STATE):
    """Insert or replace the compact stats block on submit.html. Syncs saved state first.
    Never touches the form or the packages."""
    if not os.path.exists(page):
        return False
    s = open(page, encoding="utf-8").read()
    block = submit_block(_tools(tools), persist_state(tools, state_path))
    if not block:
        return False
    if SUBMIT_START in s and SUBMIT_END in s:
        a, b = s.index(SUBMIT_START), s.index(SUBMIT_END) + len(SUBMIT_END)
        s2 = s[:a] + block + s[b:]
    elif s.count(SUBMIT_ANCHOR) == 1:
        s2 = s.replace(SUBMIT_ANCHOR, block + SUBMIT_ANCHOR, 1)
    else:
        return False
    if s2 != s:
        open(page, "w", encoding="utf-8").write(s2)
        return True
    return False


def menu_line(state):
    v, f = state.get("visits") or {}, state.get("followers") or {}
    c, a = _pos(f.get("clampdown19")), _pos(f.get("agentscouthq"))
    if not _pos(v.get("avg7")) or not (c and a):
        return ""
    return f'~{int(v["avg7"]):,} visits/day (7-day avg) \u00b7 {c + a:,} X followers'


def refresh_menu(root=".", state_path=STATE):
    """One muted line under the Sponsor button in the slide-out Menu's 'List a tool' card, on every page that has it."""
    line = menu_line(persist_state(state_path=state_path))
    if not line:
        return 0
    changed = 0
    skip = {"node_modules", "data", "scripts", "assets", "preview", "r", "report-kit", ".git"}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x not in skip]
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(d, fn)
            try:
                s = open(p, encoding="utf-8").read()
            except Exception:
                continue
            if 'class="mcta-acts"' not in s:
                continue
            s2 = MENU_RE.sub(lambda m: m.group(1) + f'<p class="mcta-stats" data-menu-stats style="margin:8px 0 0;'
                             f'color:var(--muted);font-size:12px;line-height:1.35;text-align:center">{line}</p>', s)
            if s2 != s:
                open(p, "w", encoding="utf-8").write(s2)
                changed += 1
    return changed


HERO_START = "<!--hero-stats-->"
HERO_END = "<!--/hero-stats-->"
_HERO_OPEN = '<header class="hero"><div class="wrap">'
_HERO_CSS = ("<style>.hero-top{display:flex;align-items:stretch;justify-content:space-between;gap:28px}"
             ".hero-top .hero-left{flex:1 1 auto;min-width:0}"
             ".hero-stats{flex:0 0 590px;max-width:100%;box-sizing:border-box;margin-top:0;padding:16px 18px 14px;"
             "background:var(--card);border:1px solid var(--line);border-radius:14px;text-align:left;display:flex;flex-direction:column}"
             ".hero-stats .hs-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px}"
             ".hero-stats .hs-kicker{display:flex;align-items:center;gap:7px;font-size:11px;font-weight:700;letter-spacing:.08em;"
             "text-transform:uppercase;color:var(--muted)}"
             ".hero-stats .hs-dot{width:7px;height:7px;border-radius:50%;background:#34d399;flex:none}"
             ".hero-stats .hs-link{font-size:12px;font-weight:600;white-space:nowrap}"
             ".hero-stats .hs-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;flex:1}"
             ".hero-stats .hs-cell{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:8px 10px;min-width:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}"
             ".hero-stats .hs-val{font-size:19px;font-weight:750;color:var(--text);letter-spacing:-.02em;line-height:1.15}"
             ".hero-stats .hs-lbl{margin-top:4px;font-size:11px;color:var(--muted);line-height:1.25}"
             ".hero-stats .hs-foot{margin-top:10px;font-size:11px;color:var(--muted);display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}"
             "@media (min-width:768px){.hero-stats .hs-val{font-size:26px}}"
             "@media (max-width:1023px) and (min-width:768px){.hero-stats{flex-basis:397px}.hero-stats .hs-cell{padding:8px 8px 7px}.hero-stats .hs-grid{gap:8px}}"
             "@media (max-width:767px) and (min-width:700px){.hero-stats{flex-basis:320px}.hero-stats .hs-val{font-size:20px}.hero-stats .hs-cell{padding:8px 8px 7px}.hero-stats .hs-grid{gap:8px}}"
             "@media (max-width:699px){.hero-top{flex-direction:column;gap:0}.hero-stats{flex:none;width:100%;margin:4px 0 16px}}"
             "</style>")


def hero_card(state):
    v, f = state.get("visits") or {}, state.get("followers") or {}
    c, a = _pos(f.get("clampdown19")), _pos(f.get("agentscouthq"))
    avg, v30 = _pos(v.get("avg7")), visits_30d(state)
    if not (avg and v30 and c and a):
        return ""
    cell = lambda val, lbl: f'<div class="hs-cell"><div class="hs-val">{val}</div><div class="hs-lbl">{lbl}</div></div>'
    return (f'{HERO_START}<aside class="hero-stats" aria-label="AgentScout audience and traffic">{_HERO_CSS}'
            '<div class="hs-head"><div class="hs-kicker"><span class="hs-dot" aria-hidden="true"></span>Live Audience &amp; Traffic</div>'
            '<a class="hs-link" href="submit.html">Pricing \u2192</a></div><div class="hs-grid">'
            + cell(f"~{avg:,}", "Daily visits<br>(7-day avg)")
            + cell(f"{v30:,}", "Visits<br>(last 30 days)")
            + cell(f"{c + a:,}", "Combined<br>X followers")
            + '</div><div class="hs-foot"><span>Verified via Cloudflare Analytics</span><span>Updated daily'
            + f' \u00b7 as of {_day_iso(v.get("as_of")) or _day(datetime.now(PT))}' + '</span></div>'
            f'</aside>{HERO_END}')


def refresh_home(page="index.html", state_path=STATE):
    """Homepage hero stats card beside the headline (owner-approved mockup). Wraps the eyebrow, h1 and lede in a left
    column once, then inserts or replaces the card. Numbers come from the saved sponsor stats (visits_30d falls back to data/cloudflare_traffic.json only when newer)."""
    if not os.path.exists(page):
        return False
    s = open(page, encoding="utf-8").read()
    card = hero_card(persist_state(state_path=state_path))
    if not card:
        return False
    s2 = s
    if HERO_START in s2 and HERO_END in s2:
        a, b = s2.index(HERO_START), s2.index(HERO_END) + len(HERO_END)
        s2 = s2[:a] + card + s2[b:]
    else:
        if s2.count(_HERO_OPEN) != 1 or '<div class="hero-top">' in s2:
            return False
        h = s2.index(_HERO_OPEN) + len(_HERO_OPEN)
        m = re.compile(r'\s*<form class="spanel"').search(s2, h)
        if not m:
            return False
        left = s2[h:m.start()]
        s2 = (s2[:h] + '\n  <div class="hero-top"><div class="hero-left">' + left.strip() + '</div>' + card + '</div>'
              + s2[m.start():])
    if s2 != s:
        open(page, "w", encoding="utf-8").write(s2)
        return True
    return False


if __name__ == "__main__":
    print("changed" if refresh() else "no change")
