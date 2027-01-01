"""Homepage stats, how-it-started, free tools, badges, launch board, Launch Pack, Fast-Track IndexNow line.
Run: python3 scripts/apply_growth.py
Numbers on the stats bar and the origin page are read from api/metrics.json and tools.json at build time.
"""
import datetime, html, json, os, re
from zoneinfo import ZoneInfo

import build_extras as X
import build_sponsor as BS
import build_status

B = X.B
e = X.e
PT = ZoneInfo("America/Los_Angeles")
TODAY = datetime.datetime.now(PT).date()
FAST = "https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e"
NL = ('<section id="nlblock" class="nlwrap"><div class="wrap"><div class="nlbox"><div class="nltxt"><h2>AgentScout Weekly + Free 50 AI Agents &amp; 50 MCP Servers Cheat Sheets</h2>'
      '<p>Get the 10 best new AI agent tools, copy-paste MCP workflows, and our high-res 50 AI Agents &amp; 50 MCP Servers Cheat Sheet Pack free every Wednesday — plus daily founder stack teardowns on X from <a href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> &amp; <a href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a>.</p></div>'
      '<div class="nlgo" style="display:flex;flex-wrap:wrap;gap:8px;align-items:center">'
      '<a class="btn primary" href="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout&amp;utm_medium=website&amp;utm_campaign=newsletter" data-nl>Get Free 50-Tool Cheat Sheet →</a>'
      '<a class="btn" href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer">Follow @clampdown19 on X ↗</a>'
      '<a class="btn" href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer">Follow @AgentScoutHQ ↗</a>'
      '</div></div></div></section>')
SIGNUP = ('<aside class="nlin" aria-label="Newsletter signup"><h2>Email me maker notes</h2>'
          '<p>The score stays on this page. Subscribe if you want the Wednesday maker brief. One email. Unsubscribe anytime.</p>'
          '<form class="nlgo" action="https://agentscout.beehiiv.com/subscribe" method="get" target="_blank" rel="noopener noreferrer" data-nlform>'
          '<input type="hidden" name="utm_source" value="agentscout"><input type="hidden" name="utm_medium" value="roast">'
          '<label class="sr-only" for="nl-roast-email">Email</label>'
          '<input id="nl-roast-email" name="email" type="email" required autocomplete="email" maxlength="120" placeholder="you@example.com">'
          '<button class="btn primary" type="submit">Subscribe free</button></form></aside>')
CHECK_SIGNUP = SIGNUP.replace("nl-roast-email", "nl-check-email").replace('name="utm_medium" value="roast"', 'name="utm_medium" value="checklist"').replace("The score stays on this page. ", "Your checklist stays in this browser. ")


def pt_today():
    return datetime.datetime.now(PT).date()


def week_span(day):
    start = day - datetime.timedelta(days=day.weekday())
    end = start + datetime.timedelta(days=6)
    iso = start.isocalendar()
    return start, end, f"{iso.year}-w{iso.week:02d}"


def fmt_day(day):
    return day.strftime("%b %-d, %Y")


def fmt_short(day):
    return day.strftime("%b %-d")


# A week earns #N badges only after that Pacific Sunday, and not before 2026-11-01.
# Earlier weeks had no vote log, so backfilling a rank would invent one.
RANK_NOT_BEFORE = datetime.date(2026, 11, 1)
PAGE_SIZE = 100


def load_tools():
    return json.load(open("tools.json", encoding="utf-8"))


def load_metrics(tools):
    import build_counts
    c = build_counts.require(tools)
    m = json.load(open("api/metrics.json", encoding="utf-8"))
    m["templates_count"] = int(c["bot_templates"])
    m["tools_count"] = int(c["tools"])
    m["mcp_servers_count"] = int(c["mcp_servers"])
    m["categories_count"] = int(c["categories"])
    m["indexed_pages_count"] = int(c["pages_sitemap"])
    m["pages_count"] = int(c["pages_sitemap"])
    m["x_combined_followers"] = int((c.get("followers") or {}).get("combined") or m.get("x_combined_followers") or 0)
    m["x_clampdown19_followers"] = int((c.get("followers") or {}).get("clampdown19") or m.get("x_clampdown19_followers") or 0)
    m["x_agentscouthq_followers"] = int((c.get("followers") or {}).get("agentscouthq") or m.get("x_agentscouthq_followers") or 0)
    json.dump(m, open("api/metrics.json", "w", encoding="utf-8"), indent=2)
    open("api/metrics.json", "a", encoding="utf-8").write("\n")
    return m


def comma(n):
    return f"{int(n):,}"


def finish_page(path, html_text):
    import ga4
    html_text = html_text.replace('<main class="wrap">', '<main class="wrap" data-pagefind-body>', 1)
    html_text = ga4.apply(html_text, path)
    if 'id="nlblock"' not in html_text and "<footer" in html_text:
        html_text = html_text.replace("<footer", NL + "<footer", 1)
    open(path, "w", encoding="utf-8").write(html_text)


def stats_bar(m):
    """Follower total is data/site_counts.json. Other bar figures stay on the metrics row."""
    try:
        counted = json.load(open("data/site_counts.json", encoding="utf-8"))
        combined = (counted.get("followers") or {}).get("combined")
        if combined is not None:
            m = dict(m)
            m["x_combined_followers"] = int(combined)
    except (OSError, ValueError, TypeError):
        pass
    s = open("index.html", encoding="utf-8").read()
    bar = (
        f'<div class="stats" id="dir-stats">'
        f'<a href="categories/"><b id="s-total">{comma(m["tools_count"])}</b> tools</a>'
        f'<a href="categories/mcp-servers.html"><b id="s-mcp">{comma(m["mcp_servers_count"])}</b> MCP servers</a>'
        f'<a href="mcp/status/">MCP status</a>'
        f'<a href="bot-templates/"><b>{comma(m["templates_count"])}</b> templates</a>'
        f'<a href="https://x.com/clampdown19" target="_blank" rel="noopener noreferrer"><b>{comma(m["x_combined_followers"])}</b> combined followers</a>'
        f'<a href="how-it-started.html">How it started</a></div>'
    )
    s2, n = re.subn(r'<div class="stats"(?: id="dir-stats")?>.*?</div>', bar, s, count=1, flags=re.S)
    if not n:
        raise SystemExit("stats bar not found on index.html")
    s2 = s2.replace(
        '$("s-new").textContent=d.filter(t=>t.new).length;$("s-cats").textContent=Object.keys(cats).length;',
        'var sn=$("s-new");if(sn)sn.textContent=d.filter(t=>t.new).length;var sc=$("s-cats");if(sc)sc.textContent=Object.keys(cats).length;',
    )
    open("index.html", "w", encoding="utf-8").write(s2)


def how_it_started(tools, m):
    seed = [x for x in tools if x.get("seed") and x.get("added")]
    dates = sorted(x["added"] for x in seed)
    seed_n, seed_a, seed_b = len(seed), dates[0] if dates else "", dates[-1] if dates else ""
    title = "How AgentScout started · AgentScout"
    desc = "Founder-run, mostly automated with AI agents. @clampdown19 (m lk) makes the calls. Counts come from the directory metrics file."
    body = f'''<div class="crumb"><a href="./">AgentScout</a> / How it started</div>
<section class="calm prose">
<h1 style="text-align:left">How it started</h1>
<p class="lede" style="margin-left:0;text-align:left">Founder-run, mostly automated with AI agents.</p>
<p>I'm <a href="https://x.com/clampdown19" target="_blank" rel="noopener noreferrer">@clampdown19</a> (m lk). I make the calls. AI agents do most of the daily work: tool checks, listings, link and status checks, and reports.</p>
<p>The starting catalog is {seed_n:,} tools dated {e(seed_a)} through {e(seed_b)}. As of {e(m.get("updated_display") or m.get("updated"))}, this site lists {comma(m["tools_count"])} tools, including {comma(m["mcp_servers_count"])} MCP servers, and {comma(m["templates_count"])} templates. Combined followers of @clampdown19 and @AgentScoutHQ: {comma(m["x_combined_followers"])}. Those figures are read from <a href="api/metrics.json">api/metrics.json</a> and the directory file when the page is built.</p>
<p>Listing prices are $0, $15, $49, and $99 (1 week). Refunds are on the <a href="refunds.html">refund policy</a>.</p>
<p>MCP server links are checked daily, around 7 AM PT. The <a href="mcp/status/">status page</a> shows up, down, and not-yet-checked counts from those checks. Updated daily, around 7 AM PT. A server with no check on file stays not yet checked.</p>
<p>More</p><ul class="guide-list"><li><a href="about.html">About</a></li><li><a href="launches/">This week's launches</a></li><li><a href="submit.html">Submit a tool</a></li><li><a href="refunds.html">Refunds</a></li></ul>
</section>'''
    ld = {"@context": "https://schema.org", "@type": "AboutPage", "name": title, "description": desc, "url": B + "how-it-started.html"}
    finish_page("how-it-started.html", X.shell("", title, desc, B + "how-it-started.html", body, ld))


def paid(x):
    tier = str(x.get("listing_tier") or "").lower().replace("-", "_")
    return bool(x.get("fast_track") or tier in ("fast_track", "category_pin", "featured_49", "sponsor", "weekly_sponsor"))


def week_tools(tools, start, end, current=False):
    rows = [x for x in tools if not x.get("seed") and not x.get("catalog_only") and start.isoformat() <= (x.get("added") or "") <= end.isoformat()]
    wid = week_span(start)[2]
    rows = rank_rows(rows, start, end, wid, freeze=end < pt_today())
    if current:
        have = {x["slug"] for x in rows}
        rows += [x for x in tools if paid(x) and x["slug"] not in have]
    return rows


RANK_NOTE = (
    "Weekly ranks use real signals including listing page views, GitHub stars gained, and visitor ratings. "
    "Never paid."
)


def _snap_dates(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(fn[:-5] for fn in os.listdir(folder) if fn.endswith(".json") and len(fn) == 15)


def _snap_on_or_before(folder, day):
    iso = day.isoformat() if hasattr(day, "isoformat") else str(day)
    prior = [d for d in _snap_dates(folder) if d <= iso]
    return prior[-1] if prior else None


def _load_snap(folder, day):
    if not day:
        return {}
    path = os.path.join(folder, f"{day}.json")
    if not os.path.exists(path):
        return {}
    return json.load(open(path, encoding="utf-8"))


def bay(rating):
    """Same Bayesian score as build_leaderboard.bay."""
    if not rating or not rating.get("count"):
        return 0.0
    return (float(rating["avg"]) * int(rating["count"]) + 12) / (int(rating["count"]) + 3)


def _reviews_by(slug, end):
    """Approved reviews with a timestamp on or before the Pacific week end."""
    path = "reviews.json"
    if not os.path.exists(path):
        return []
    tools = json.load(open(path, encoding="utf-8")).get("tools") or {}
    cutoff = datetime.datetime.combine(end + datetime.timedelta(days=1), datetime.time(), PT).timestamp() * 1000
    out = []
    for rev in (tools.get(slug) or {}).get("reviews") or []:
        ts = rev.get("ts") or 0
        if ts and ts < cutoff:
            out.append(rev)
    return out


def launch_views_path(wid):
    return f"data/launch-views/{wid}.json"


def load_launch_views(wid):
    """Listing page views for one ISO week. A missing or unreadable file is zero views."""
    path = launch_views_path(wid)
    if not os.path.exists(path):
        return {}
    try:
        payload = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    views = payload.get("views") if isinstance(payload, dict) else None
    return views if isinstance(views, dict) else {}


def _view_counts(views, slug):
    row = views.get(slug) if isinstance(views, dict) else None
    if not isinstance(row, dict):
        return 0, 0
    try:
        page_views = max(0, int(row.get("views") or 0))
    except (TypeError, ValueError):
        page_views = 0
    try:
        visits = max(0, int(row.get("visits") or 0))
    except (TypeError, ValueError):
        visits = 0
    return page_views, visits


def week_signals(start, end):
    """Snapshot dates that can measure this Pacific week. Missing brackets stay unused."""
    day_before = start - datetime.timedelta(days=1)
    star_base = _snap_on_or_before("data/stars", day_before)
    star_end = _snap_on_or_before("data/stars", end)
    stars_ok = bool(
        star_base and star_end and star_base >= day_before.isoformat() and star_end >= start.isoformat() and star_base < star_end
    )
    rate_base = _snap_on_or_before("data/ratings", day_before)
    rate_end = _snap_on_or_before("data/ratings", end)
    ratings_ok = bool(rate_base and rate_end and rate_end >= start.isoformat())
    wid = week_span(start)[2]
    views_path = launch_views_path(wid)
    views_ok = os.path.exists(views_path)
    return {
        "stars": {
            "available": stars_ok,
            "baseline": star_base if stars_ok else None,
            "end": star_end if stars_ok else None,
            "reason": None if stars_ok else "No GitHub star snapshots bracket this Pacific week, so stars gained that week are not counted.",
        },
        "ratings": {
            "available": ratings_ok,
            "baseline": rate_base if ratings_ok else None,
            "end": rate_end if ratings_ok else None,
            "reason": None if ratings_ok else "No visitor-rating snapshots cover this Pacific week.",
        },
        "page_views": {
            "available": views_ok,
            "path": views_path if views_ok else None,
            "reason": None if views_ok else "No listing page-view file for this week, so page views count as zero.",
        },
    }


def score_week(rows, start, end):
    signals = week_signals(start, end)
    stars0 = _load_snap("data/stars", signals["stars"]["baseline"]) if signals["stars"]["available"] else {}
    stars1 = _load_snap("data/stars", signals["stars"]["end"]) if signals["stars"]["available"] else {}
    rate0 = _load_snap("data/ratings", signals["ratings"]["baseline"]) if signals["ratings"]["available"] else {}
    rate1 = _load_snap("data/ratings", signals["ratings"]["end"]) if signals["ratings"]["available"] else {}
    views = load_launch_views(week_span(start)[2])
    week_start_ms = datetime.datetime.combine(start, datetime.time(), PT).timestamp() * 1000
    raw = []
    for x in rows:
        slug = x["slug"]
        stars_gained = 0
        if signals["stars"]["available"] and x.get("github") and slug in stars0 and slug in stars1:
            stars_gained = max(0, int(stars1[slug]) - int(stars0[slug]))
        ratings_gained = 0
        rating_count = 0
        if signals["ratings"]["available"]:
            rating_count = int(rate1.get(slug) or 0)
            ratings_gained = max(0, rating_count - int(rate0.get(slug) or 0))
        reviews = _reviews_by(slug, end)
        reviews_gained = sum(1 for rev in reviews if (rev.get("ts") or 0) >= week_start_ms)
        if reviews and rating_count < len(reviews):
            rating_count = len(reviews)
        bay_week = 0.0
        if ratings_gained or reviews_gained:
            if reviews:
                avg = sum(float(rev.get("stars") or 0) for rev in reviews) / len(reviews)
                bay_week = bay({"avg": avg, "count": max(rating_count, len(reviews))})
            elif rating_count:
                bay_week = bay({"avg": 0, "count": rating_count})
        page_views, visits = _view_counts(views, slug)
        raw.append({
            "slug": slug,
            "name": x.get("name") or slug,
            "stars_gained": stars_gained,
            "ratings_gained": ratings_gained,
            "reviews_gained": reviews_gained,
            "rating_count": rating_count,
            "bay": round(bay_week, 4),
            "page_views": page_views,
            "visits": visits,
            "tool": x,
        })
    max_stars = max((r["stars_gained"] for r in raw), default=0)
    max_bay = max((r["bay"] for r in raw), default=0)
    max_views = max((r["page_views"] for r in raw), default=0)
    use_stars = signals["stars"]["available"] and max_stars > 0
    use_bay = max_bay > 0
    use_views = signals["page_views"]["available"] and max_views > 0
    for r in raw:
        parts = []
        if use_stars:
            parts.append(r["stars_gained"] / max_stars)
        if use_bay:
            parts.append(r["bay"] / max_bay)
        if use_views:
            parts.append(r["page_views"] / max_views)
        r["score"] = round(sum(parts) / len(parts), 6) if parts else 0.0
    raw.sort(key=lambda r: (-r["score"], -r["page_views"], -r["visits"], -r["stars_gained"], (r["name"] or "").lower()))
    return raw, signals, use_stars, use_bay, use_views


def rank_path(wid):
    return f"data/launch-ranks/{wid}.json"


def freeze_week(rows, start, end, wid):
    path = rank_path(wid)
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    scored, signals, use_stars, use_bay, use_views = score_week(rows, start, end)
    used = []
    if use_stars:
        used.append("stars_gained")
    if use_bay:
        used.append("bay")
    if use_views:
        used.append("page_views")
    weights = {name: round(1.0 / len(used), 6) for name in used} if used else {}
    payload = {
        "week": wid,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "frozen": pt_today().isoformat(),
        "formula": "Each available signal is divided by that week's maximum, then the available signals are averaged. Ties break by listing page views, then visits, then stars gained, then name.",
        "weights": weights,
        "signals": signals,
        "top": [
            {
                "rank": i,
                "slug": r["slug"],
                "name": r["name"],
                "score": r["score"],
                "stars_gained": r["stars_gained"],
                "ratings_gained": r["ratings_gained"],
                "reviews_gained": r["reviews_gained"],
                "rating_count": r["rating_count"],
                "bay": r["bay"],
                "page_views": r["page_views"],
                "visits": r["visits"],
            }
            for i, r in enumerate(scored[:10], 1)
        ],
    }
    os.makedirs("data/launch-ranks", exist_ok=True)
    json.dump(payload, open(path, "w", encoding="utf-8"), indent=2)
    open(path, "a", encoding="utf-8").write("\n")
    return payload


def rank_rows(rows, start, end, wid, freeze=False):
    if not rows:
        return rows
    if freeze and end >= RANK_NOT_BEFORE:
        frozen = freeze_week(rows, start, end, wid)
        order = {item["slug"]: item["rank"] for item in frozen.get("top") or []}
        scored, _, _, _, _ = score_week(rows, start, end)
        by_slug = {r["slug"]: r for r in scored}
        def key(x):
            if x["slug"] in order:
                return (0, order[x["slug"]], 0, 0, 0, "")
            r = by_slug.get(x["slug"]) or {}
            return (
                1,
                -float(r.get("score") or 0),
                -int(r.get("page_views") or 0),
                -int(r.get("visits") or 0),
                -int(r.get("stars_gained") or 0),
                (x.get("name") or "").lower(),
            )
        return sorted(rows, key=key)
    scored, _, _, _, _ = score_week(rows, start, end)
    order = {r["slug"]: i for i, r in enumerate(scored)}
    return sorted(rows, key=lambda x: order.get(x["slug"], 10**6))


def launch_svg(slug, rank, label):
    os.makedirs("badges/launch", exist_ok=True)
    text = html.escape(f"#{rank} this week")
    sub = html.escape(label)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="260" height="54" viewBox="0 0 260 54" role="img" aria-label="Launched on AgentScout, {text}">
<rect x=".75" y=".75" width="258.5" height="52.5" rx="10" fill="#0E1015" stroke="url(#asborder)" stroke-width="1.5"/>
<defs><linearGradient id="aslogo" gradientUnits="userSpaceOnUse" x1="14.5" y1="15.5" x2="34.5" y2="35.5"><stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#22d3ee"/></linearGradient><linearGradient id="asborder" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#818cf8"/><stop offset=".55" stop-color="#38bdf8"/><stop offset="1" stop-color="#22d3ee"/></linearGradient></defs><g transform="translate(10.5 11.5)"><circle cx="13.5" cy="13.5" r="7.5" fill="#2a4f86"/><circle cx="13.5" cy="13.5" r="9" fill="none" stroke="#ffffff" stroke-width="3"/><path d="M20.3 20.3L28 28" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round"/><path d="M13.5 8.2Q14.2 12.8 18.8 13.5Q14.2 14.2 13.5 18.8Q12.8 14.2 8.2 13.5Q12.8 12.8 13.5 8.2Z" fill="url(#aslogo)"/></g>
<text x="50" y="22" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="10.5" font-weight="600" letter-spacing=".08em" fill="#22d3ee">#{rank} THIS WEEK</text>
<text x="50" y="40" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="17" font-weight="700" fill="#ffffff">AgentScout</text></svg>'''
    open(f"badges/launch/{slug}.svg", "w", encoding="utf-8").write(svg)


def clear_launch_svgs():
    folder = "badges/launch"
    if not os.path.isdir(folder):
        return
    for fn in os.listdir(folder):
        if fn.endswith(".svg"):
            os.remove(os.path.join(folder, fn))


def closed_rank_week(tools):
    """Latest ISO week that has fully ended in PT and is eligible for a rank badge."""
    today = pt_today()
    best = None
    for x in tools:
        if x.get("seed") or not x.get("added"):
            continue
        try:
            a, b, w = week_span(datetime.date.fromisoformat(x["added"]))
        except ValueError:
            continue
        if b < today and b >= RANK_NOT_BEFORE and (best is None or b > best[1]):
            best = (a, b, w)
    return best


def assign_ranks(tools):
    """#N this week only after the Pacific week has ended. Nothing is backfilled."""
    X.LAUNCH_RANKS.clear()
    clear_launch_svgs()
    found = closed_rank_week(tools)
    if not found:
        return None
    a, b, w = found
    label = f"{fmt_short(a)}–{fmt_short(b)}"
    frozen = freeze_week(week_tools_unranked(tools, a, b), a, b, w)
    for item in frozen.get("top") or []:
        launch_svg(item["slug"], item["rank"], label)
        X.LAUNCH_RANKS[item["slug"]] = (item["rank"], w, label)
    return found


def week_tools_unranked(tools, start, end):
    return [x for x in tools if not x.get("seed") and not x.get("catalog_only") and start.isoformat() <= (x.get("added") or "") <= end.isoformat()]


def _added_short(iso):
    try:
        return datetime.date.fromisoformat(iso).strftime("%b %-d")
    except ValueError:
        return iso


def _logo_file(logo):
    path = (logo or "").strip()
    if not path or path.startswith(("http://", "https://")):
        return path if path.startswith("http") else ""
    rel = path.lstrip("/")
    return rel if os.path.isfile(rel) else ""


def _launch_logo(x, eager):
    """Stored logo, same file the tool page uses. A missing file falls back to the letter avatar."""
    rel = _logo_file(x.get("logo") or "")
    if not rel:
        return ""
    src = rel if rel.startswith("http") else "../" + rel
    loading = "eager" if eager else "lazy"
    decode = "" if eager else ' decoding="async"'
    return (f'<img src="{e(src)}" alt="{e(x.get("name") or "Tool")} logo" width="40" height="40" loading="{loading}"{decode} {X.ONERR}>')


def _fit_names(prefix, names, limit=156):
    """A meta description that ends on a whole tool name. Extra names become 'and more'."""
    chosen = []
    for name in names:
        body = ", ".join(chosen + [name])
        trial = f"{prefix} Top: {body}."
        if len(trial) <= limit:
            chosen.append(name)
            continue
        break
    if not names:
        return prefix
    if not chosen:
        return f"{prefix} Top: {names[0]} and more."
    if len(chosen) < len(names):
        return f"{prefix} Top: {', '.join(chosen)} and more."
    return f"{prefix} Top: {', '.join(chosen)}."


def _page_name(wid, current, n):
    if current:
        return "index.html" if n == 1 else f"page-{n}.html"
    return f"{wid}.html" if n == 1 else f"{wid}-p{n}.html"


def launch_page(tools, start, end, wid, current):
    rows = week_tools(tools, start, end, current=current)
    label = f"{fmt_short(start)} – {fmt_day(end)}"
    open_week = end >= pt_today()
    weeks = sorted({week_span(datetime.date.fromisoformat(x["added"]))[2] for x in tools if not x.get("seed") and not x.get("catalog_only") and x.get("added")})
    weeks = [w for w in weeks if os.path.exists(f"launches/{w}.html")]
    other = " · ".join(f'<a href="{w}.html">{e(w)}</a>' for w in weeks if w != wid)
    if current:
        other = f'<a href="{wid}.html">This week’s archive</a>' + ((" · " + other) if other else "")
    # TASK-28: one page per week; the shared 12-per-page pager (pagination.js)
    # pages the full list client-side, so no server-side 100-item chunks.
    pages = [rows]
    npages = len(pages)
    indexable = current or len(rows) >= 10
    urls = []
    os.makedirs("launches", exist_ok=True)
    for n, chunk in enumerate(pages, 1):
        name = _page_name(wid, current, n)
        path = f"launches/{name}"
        canon = B + ("launches/" if current and n == 1 else f"launches/{name}")
        if open_week:
            h1 = f"AI agent tools launched this week ({label})"
        else:
            h1 = f"AI agent tools launched {label}"
        if n > 1:
            h1 += f", page {n}"
        title = f"Launches {fmt_short(start)}–{fmt_short(end)}"
        if n > 1:
            title += f" p{n}"
        title += " · AgentScout"
        if len(title) > 60:
            title = title[:60].rsplit(" ", 1)[0]
        top_names = [x["name"] for x in chunk[:3]]
        prefix = f"{len(rows)} tools added {label}."
        if npages > 1:
            prefix += f" Page {n} of {npages}."
        ranked = ("Provisional order for the open week. " if open_week else "Final order for that closed week. ") + RANK_NOTE
        prefix = f"{prefix} {ranked}"
        visible = _fit_names(prefix, top_names, limit=10_000)
        desc = _fit_names(prefix, top_names, limit=156)
        when = "this week" if open_week else label
        top = chunk[:3]
        qa = (f"The newest additions on this page are {e(', '.join(x['name'] for x in top))}." if top else "No tools were added in this week.")
        qa += f" This page covers tools launched {e(when)}. {e(RANK_NOTE)} Ties break by listing page views, then visits, then stars gained, then name."
        items = []
        list_items = []
        offset = (n - 1) * PAGE_SIZE
        for i, x in enumerate(chunk, 1):
            pos = offset + i
            letter = e((x.get("name") or "?").strip()[:1].upper() or "?")
            tool_url = f"../tools/{e(x['slug'])}.html"
            img = _launch_logo(x, eager=(i <= 4))
            rank = f" lb-rank-{pos}" if pos <= 3 else ""
            flag = '<span class="b">Fast-Track</span>' if paid(x) else ""
            items.append(
                f'<li class="card tile lb-card" data-slug="{e(x["slug"])}" data-added="{e(x.get("added") or "")}">'
                f'<b class="lb-rank{rank}" aria-label="Rank {pos}">{pos}</b>'
                f'<span class="ico"><span aria-hidden="true" data-l="{letter}"></span>{img}</span>'
                f'<div class="lb-body"><h2 class="lb-name"><a href="{tool_url}">{e(x["name"])}</a></h2>'
                f'<div class="lb-meta"><span class="b cat">{e(x.get("category") or "")}</span>'
                f'<span>added {_added_short(x.get("added") or "")}</span>{flag}</div>'
                f'<p class="lb-desc">{e(x.get("description") or "")}</p>'
                f'<a class="lb-more" href="{tool_url}">More</a></div>'
                f'<div class="lb-side"><div class="lb-vote">'
                f'<button class="vote" data-vote="{e(x["slug"])}" aria-pressed="false" title="Upvote (one per visitor per day)">▲ Vote · <span>0</span></button>'
                f'<span class="lb-today" data-today>+0 today</span></div>'
                f'<a class="btn" href="{tool_url}">View</a></div></li>'
            )
            list_items.append({"@type": "ListItem", "position": pos, "name": x["name"], "url": f"{B}tools/{x['slug']}.html"})
        body = f'''<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Launches</a> / {e(label)}</div>
<section class="lb-board calm">
<header class="lb-hero">
<h1 class="lb-title">{e(h1)}</h1>
<p class="lede lb-sub">{e(visible)}</p>
<div class="st-counts lb-stats" aria-label="This launch week">
<span class="st-count"><b>{len(rows)}</b><span> tools this week</span></span>
<span class="st-count"><b data-today-total>0</b><span> votes today</span></span>
<span class="st-count"><b class="lb-range">{e(label)}</b><span> {"this week" if open_week else "dates"}</span></span>
</div>
</header>
<div class="lb-qa"><p><b>Quick answer:</b> {qa}</p></div>
<p class="lb-ctas"><a class="btn lb-cta lb-cta-new" href="../new.html">New tools</a><a class="btn lb-cta lb-cta-free" href="../submit.html">Submit free</a><a class="btn lb-cta lb-cta-fast" href="{FAST}">Fast-Track ($15)</a></p>
<ol class="lb-grid" data-pg>{"".join(items) or "<li>No tools were added in this week.</li>"}</ol>
<p class="muted">Other weeks: {other or "—"}</p>
</section>
<script src="../pagination.js?v={__import__("build_tasks").ASSET_V}" defer></script>'''
        ld = {"@context": "https://schema.org", "@graph": [
            {"@type": "CollectionPage", "name": h1, "description": desc, "url": canon},
            {"@type": "ItemList", "name": h1, "numberOfItems": len(chunk), "itemListElement": list_items},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "AgentScout", "item": B},
                {"@type": "ListItem", "position": 2, "name": "Launches", "item": B + "launches/"},
                {"@type": "ListItem", "position": 3, "name": label if n == 1 else f"{label}, page {n}", "item": canon},
            ]},
        ]}
        page = X.shell("../", title, desc, canon, body, ld)
        extra = ""
        # A week with a real list is index, follow and canonical to itself.
        # A closed week under 10 tools stays noindex. build_seo_follow must not
        # point the real pages back at the launches hub.
        if indexable:
            extra += '<meta name="robots" content="index, follow">'
        else:
            extra += '<meta name="robots" content="noindex,follow">'
        # TASK-28: one page per week, so there are no prev/next pages.
        if extra:
            page = page.replace("</head>", extra + "</head>", 1)
        finish_page(path, page)
        if indexable:
            urls.append(canon)
    return urls


def _week_archive_slugs(wid):
    """Slugs already published for a week, including older paginated extra pages."""
    slugs = set()
    folder = "launches"
    if not os.path.isdir(folder):
        return slugs
    for fn in os.listdir(folder):
        if fn == f"{wid}.html" or re.fullmatch(rf"{re.escape(wid)}-page-\d+\.html", fn):
            text = open(os.path.join(folder, fn), encoding="utf-8").read()
            slugs.update(re.findall(r'data-slug="([^"]+)"', text))
    return slugs


def _week_needs_rebuild(tools, start, end, wid, current_wid):
    """Rebuild the open week every run. Rebuild a closed week only when tools are missing
    or the page is still marked provisional after that Pacific Sunday."""
    if wid == current_wid:
        return True
    path = f"launches/{wid}.html"
    if not os.path.exists(path):
        return True
    expected = {x["slug"] for x in week_tools_unranked(tools, start, end)}
    if expected - _week_archive_slugs(wid):
        return True
    if end < pt_today():
        text = open(path, encoding="utf-8").read()
        if "Provisional order for the open week" in text:
            return True
    return False


def launches(tools):
    assign_ranks(tools)
    if os.path.isdir("launches"):
        for fn in os.listdir("launches"):
            if re.fullmatch(r"page-\d+\.html", fn) or re.fullmatch(r"\d{4}-w\d{2}-p\d+\.html", fn):
                os.remove(os.path.join("launches", fn))
    start, end, wid = week_span(pt_today())
    seen = {}
    for x in tools:
        if x.get("seed") or not x.get("added"):
            continue
        a, b, w = week_span(datetime.date.fromisoformat(x["added"]))
        seen[w] = (a, b)
    seen[wid] = (start, end)
    urls = []
    current_rows = week_tools(tools, start, end, current=True)
    with_logo = sum(1 for x in current_rows if _logo_file(x.get("logo") or ""))
    print(f"launch logos this week: {with_logo}/{len(current_rows)} stored logo files")
    rebuilt = []
    for w, (a, b) in sorted(seen.items()):
        if not _week_needs_rebuild(tools, a, b, w, wid):
            archive = f"launches/{w}.html"
            if os.path.exists(archive):
                urls.append(B + f"launches/{w}.html")
            continue
        rebuilt.append(w)
        urls += launch_page(tools, a, b, w, current=False)
        if w == wid:
            urls += launch_page(tools, a, b, w, current=True)
    if rebuilt:
        print("launch weeks rebuilt:", ", ".join(rebuilt))
    import build_redirects; build_redirects.scrub_redirected_listings(tools)
    # shell() copies data/detail.tpl, whose Submit button is the old GitHub issue form.
    # Stamp the shared index.html nav and footer before these pages are considered done.
    import build_seo_new
    build_seo_new.unify_all_nav_and_footer()
    # launches() runs after the sitewide consent/track pass and the Pagefind
    # annotation. Put those back on every rebuilt board, including the Monday freeze.
    stamp_launch_chrome(rebuilt)
    return urls


def _launch_page_paths(wid):
    paths = [f"launches/{wid}.html"]
    start, _end, current = week_span(pt_today())
    if wid == current:
        paths.append("launches/index.html")
    return [path for path in paths if os.path.exists(path)]


def _launch_lastmod(path):
    import build_extras as _X
    want = B + ("launches/" if path == "launches/index.html" else path)
    for url, lastmod in _X.sitemap_read_union():
        if url.rstrip("/") == want.rstrip("/") or url == want:
            return lastmod or pt_today().isoformat()
    return pt_today().isoformat()


def stamp_launch_chrome(weeks=None):
    """Keep privacy consent, shared scripts, and Pagefind metadata on launch boards.

    build_site.py rebuilds these pages after sitewide() and search annotation, so a
    fresh launch_page() write would otherwise drop the banner, consent.js, track.js,
    and the hidden Pagefind spans.
    """
    import build_tasks
    import build_search
    if weeks is None:
        weeks = []
        if os.path.isdir("launches"):
            weeks = sorted({
                fn[:10] for fn in os.listdir("launches")
                if re.fullmatch(r"\d{4}-w\d{2}\.html", fn)
            })
            if os.path.exists("launches/index.html"):
                weeks.append(week_span(pt_today())[2])
    seen = set()
    for wid in weeks:
        for path in _launch_page_paths(wid):
            if path in seen:
                continue
            seen.add(path)
            s = open(path, encoding="utf-8").read()
            depth = "../" * path.count("/")
            s = build_tasks.ensure_shared_scripts(path, s, depth)
            lastmod = _launch_lastmod(path)
            marks = [
                'data-pagefind-filter="type:Pages"',
                f'data-pagefind-sort="date:{lastmod}"',
                'data-pagefind-meta="type:Pages"',
            ]
            marker = '<span id="pfm" hidden>' + "".join(f"<span {bit}></span>" for bit in marks) + "</span>"
            s = build_search.MK_RE.sub("", s)
            s = re.sub(r'<main(?![^>]*data-pagefind-body)([^>]*)>', r'<main\1 data-pagefind-body>', s, count=1)
            if "</head>" in s:
                head, body = s.split("</head>", 1)
                body = re.sub(
                    r'<h1(?![^>]*data-pagefind-weight)(\s[^>]{0,300})?>',
                    lambda m: "<h1" + (m.group(1) or "") + ' data-pagefind-weight="10">',
                    body,
                    count=1,
                )
                s = head + "</head>" + body
            if 'id="pfm"' not in s:
                s = s.replace("</main>", marker + "</main>", 1)
            open(path, "w", encoding="utf-8").write(s)


def patch_tool_badges(tools):
    n = 0
    for x in tools:
        path = f"tools/{x['slug']}.html"
        if not os.path.exists(path):
            continue
        s = open(path, encoding="utf-8").read()
        start = s.find(">Badge for makers</h2>")
        start2 = s.find(">Get your badge</h2>")
        anchor = start if start >= 0 else start2
        if anchor < 0:
            continue
        h = s.rfind("<h2", 0, anchor)
        i = s.find('<div class="embeds">', h)
        if i < 0:
            continue
        depth = 0
        j = i
        end = None
        while j < len(s):
            if s.startswith("<div", j):
                depth += 1
                j = s.find(">", j) + 1
                continue
            if s.startswith("</div>", j):
                depth -= 1
                j += 6
                if depth == 0:
                    end = j
                    break
                continue
            j += 1
        if end is None:
            continue
        block = X.badge_html(x, "../")
        s = s[:h] + block + s[end:]
        s = re.sub(r'<aside class="botstore-cta".*?</aside>', '', s, count=1, flags=re.S)
        s = s.replace("Upvotes and saves stay on this device.", "Saves stay on this device. Upvotes are one per visitor per day.")
        import tool_banner
        s = tool_banner.ensure(s)  # keep the Bot Store strip when badge HTML is rewritten
        open(path, "w", encoding="utf-8").write(s)
        n += 1
    print("badge boxes", n)


def badge_page_note():
    path = "badges.html"
    if not os.path.exists(path):
        return
    s = open(path, encoding="utf-8").read()
    note = ('<h2 style="font-size:18px;margin:32px 0 8px">#N this week</h2>'
            '<p>After a Pacific week has ended (Monday through Sunday), the top 10 tools on that week’s <a href="launches/">launch board</a> get a badge with the rank and the week baked into the image, so it still says the truth later. '
            + RANK_NOTE + ' '
            'A week that is still open does not get a rank badge. Showing a badge is a thank-you. It does not change your rank and it does not earn a Featured spot.</p>')
    if "#N this week" not in s:
        s = s.replace("<h2 id=\"featured-badge\"", note + "<h2 id=\"featured-badge\"", 1)
        if "#N this week" not in s:
            s = s.replace("</section>", note + "</section>", 1)
    s = s.replace("makers who show the badge get a free Featured spot", "thank you for listing — the badge is optional and does not change placement")
    open(path, "w", encoding="utf-8").write(s)


def tool_card(slug, name, desc, icon):
    return (f'<div class="card tile" style="position:relative"><a class="stretch" href="free-tools/{slug}.html" aria-label="{e(name)}"></a>'
            f'<div class="ct"><span class="ico"><span aria-hidden="true">{icon}</span></span><div class="tn"><h3>{e(name)}</h3><div class="badges"><span class="b new">Free</span></div></div></div>'
            f'<p class="hook">{e(desc)}</p></div>')


def free_tools():
    os.makedirs("free-tools", exist_ok=True)
    roast_inner = f'''<div class="crumb"><a href="../">AgentScout</a> / <a href="../free-tools.html">Free tools</a> / Roast My AI Tool Listing</div>
<section class="calm prose wide"><h1 style="text-align:left">Roast My AI Tool Listing</h1>
<p class="lede" style="margin-left:0;text-align:left">Paste a tool URL. We fetch the public page and score the title, one-line pitch, pricing clarity, OG image, JSON-LD, llms.txt, and whether AgentScout already lists it.</p>
<p class="muted">The URL is sent to the AgentScout worker so it can fetch the page. No paid APIs. Private and local addresses are blocked.</p>
<div style="border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:18px 0;background:var(--card)">
<form id="rf"><label style="display:block;margin:0 0 6px;font-weight:600" for="ru">Tool URL</label>
<div style="display:flex;gap:8px;flex-wrap:wrap"><input id="ru" inputmode="url" autocomplete="url" placeholder="https://example.com" style="flex:1 1 220px;min-width:0;min-height:44px;padding:0 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);font:inherit;box-sizing:border-box">
<button class="btn primary" id="rb" type="submit">Score this listing</button></div></form></div>
<div id="rout" aria-live="polite"></div>
{SIGNUP}
</section><script src="../free_tools_js/roast.js"></script>'''
    check_items = [
        ("pitch", "Write a one-line pitch a stranger can repeat."),
        ("price", "Put pricing on the page: free, paid, or a link to the price."),
        ("title", "Set a page title and a meta description."),
        ("og", "Add an Open Graph image."),
        ("jsonld", "Add JSON-LD (SoftwareApplication or Organization)."),
        ("llms", "Publish llms.txt. The free generator can draft one."),
        ("robots", "Do not block the whole site in robots.txt."),
        ("submit", "Submit the tool free on AgentScout, or buy Fast-Track ($15) for same-day review."),
        ("badge", "Optional: add your AgentScout badge. It does not change your rank."),
        ("x", "Post the launch on X."),
        ("news", "Tell your newsletter list."),
        ("index", "Submit your sitemap to Google, and ping Bing and IndexNow."),
        ("roast", "Run Roast My AI Tool Listing on the URL."),
    ]
    lis = "".join(f'<li><label><input type="checkbox" value="{i}"> {e(lab)}</label></li>' for i, lab in check_items)
    check_inner = f'''<div class="crumb"><a href="../">AgentScout</a> / <a href="../free-tools.html">Free tools</a> / Launch day checklist</div>
<section class="calm prose wide"><h1 style="text-align:left">AI Tool Launch Day Checklist</h1>
<p class="lede" style="margin-left:0;text-align:left">Work through launch day. Progress stays in this browser.</p>
<p id="lprog" style="font-weight:700">0 of {len(check_items)} done</p>
<ul class="chk-list" id="lchks">{lis}</ul>
<p><a href="roast-my-ai-tool-listing.html">Roast My AI Tool Listing</a> · <a href="../submit.html">Submit free</a> · <a href="{FAST}">Fast-Track ($15)</a> · <a href="../launches/">This week’s launch board</a></p>
{CHECK_SIGNUP}
</section><script src="../free_tools_js/launch-checklist.js"></script>'''
    pages = [
        ("free-tools/roast-my-ai-tool-listing.html", "Roast My AI Tool Listing (free) · AgentScout", "Score an AI tool URL for title, pitch, pricing, OG image, JSON-LD, llms.txt, and an AgentScout listing. Free.", roast_inner, "roast-my-ai-tool-listing.html"),
        ("free-tools/ai-tool-launch-day-checklist.html", "AI Tool Launch Day Checklist (free) · AgentScout", "Interactive launch-day checklist for an AI tool. Progress stays in your browser. Free.", check_inner, "ai-tool-launch-day-checklist.html"),
    ]
    urls = []
    for path, title, desc, inner, slug in pages:
        canon = B + path
        ld = {"@context": "https://schema.org", "@type": "WebApplication", "name": title.split(" (")[0], "url": canon, "description": desc, "isAccessibleForFree": True, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}
        finish_page(path, X.shell("../", title, desc, canon, inner, ld))
        urls.append(canon)
    cards = tool_card("roast-my-ai-tool-listing", "Roast My AI Tool Listing", "Paste a URL and get a score plus concrete fixes for the title, pitch, pricing, OG image, schema, llms.txt, and AgentScout listing.", "🔥")
    cards += tool_card("ai-tool-launch-day-checklist", "AI Tool Launch Day Checklist", "Check off directories, IndexNow, an X post, your newsletter, and badges. Progress stays in this browser.", "✅")
    edits = (
        ("free-tools.html", r'(<h2 id="agentscout-tools"[^>]*>.*?<div class="grid">)'),
        ("index.html", r'(<section id="xfree"[^>]*>.*?<div class="grid fill">)'),
    )
    for path, pat in edits:
        if not os.path.exists(path):
            continue
        s = open(path, encoding="utf-8").read()
        if "roast-my-ai-tool-listing.html" not in s:
            s2, n = re.subn(pat, lambda m: m.group(1) + cards, s, count=1, flags=re.S)
            if n:
                s = s2
        s = s.replace("All 18 calculators", "All 20 calculators")
        open(path, "w", encoding="utf-8").write(s)
    return urls


def chrome():
    s = open("index.html", encoding="utf-8").read()
    s = s.replace('<a href="news.html">News</a><a class="navvid"', '<a href="news.html">News</a><a href="launches/">Launches</a><a class="navvid"', 1)
    s = s.replace(
        '<a href="new.html">New tools</a> · <a href="news.html">Agent news</a>',
        '<a href="new.html">New tools</a> · <a href="launches/">Launches</a> · <a href="mcp/status/">MCP status</a> · <a href="news.html">Agent news</a>',
        1,
    )
    tag = " Founder-run, mostly automated with AI agents."
    needle = "We check every link, label pricing as the makers state it, and say so when a claim is unverified."
    if tag.strip() not in s:
        s = s.replace(needle, needle + tag, 1)
    open("index.html", "w", encoding="utf-8").write(s)
    about = open("about.html", encoding="utf-8").read()
    lede = "A curated, link-checked directory of "
    if "Founder-run, mostly automated with AI agents." not in about and lede in about:
        about = about.replace("updated daily.</p>", "updated daily. Founder-run, mostly automated with AI agents.</p>", 1)
        open("about.html", "w", encoding="utf-8").write(about)
    mcp = open("mcp/index.html", encoding="utf-8").read()
    link = ' <a href="status/">MCP server status</a> shows up, down, and not-yet-checked counts. Updated daily, around 7 AM PT.'
    if "MCP server status" not in mcp:
        mcp = mcp.replace("connect to the free AgentScout MCP server</a>.", "connect to the free AgentScout MCP server</a>." + link, 1)
        open("mcp/index.html", "w", encoding="utf-8").write(mcp)
    new = open("new.html", encoding="utf-8").read()
    if "launches/" not in new.split("<h1", 1)[-1][:800]:
        new = new.replace("</h1>", '</h1><p><a href="launches/">Weekly launch board</a> ranks each closed week by GitHub stars gained and visitor ratings. Never paid.</p>', 1)
    def wrap(m):
        slug = m.group(1)
        inner = m.group(2)
        return (f'<div class="card rcard"><a class="stretch" href="tools/{slug}.html">{inner}</a>'
                f'<div class="acts"><button class="vote" data-vote="{slug}" aria-pressed="false" title="Upvote (one per visitor per day)"><span>0</span></button></div></div>')
    new2, n = re.subn(r'<a class="card rcard" href="tools/([a-z0-9-]+)\.html">(.*?)</a>', wrap, new, flags=re.S)
    if n:
        new = new2
    open("new.html", "w", encoding="utf-8").write(new)


def insert_launch_pack():
    block = BS.launch_pack_html()
    targets = {
        "submit.html": '<h2 id="free-form"',
        "index.html": "<!--SPONSOR-CTA-END-->",
    }
    for path, anchor in targets.items():
        if not os.path.exists(path):
            continue
        s = open(path, encoding="utf-8").read()
        s = re.sub(r'<aside id="launch-pack".*?</aside>', "", s, count=1, flags=re.S)
        if anchor not in s:
            continue
        s = s.replace(anchor, block + anchor, 1)
        open(path, "w", encoding="utf-8").write(s)


def patch_indexnow(text):
    pairs = [
        ("and a dedicated launch post on @AgentScoutHQ and @clampdown19.",
         "and a dedicated launch post on @AgentScoutHQ and @clampdown19. Submitted to Google via sitemap the same day, and pinged to Bing and IndexNow."),
        ("and a launch post on @AgentScoutHQ and @clampdown19.",
         "and a launch post on @AgentScoutHQ and @clampdown19. Submitted to Google via sitemap the same day, and pinged to Bing and IndexNow."),
        ("Launch post on @AgentScoutHQ and @clampdown19</span>",
         "Launch post on @AgentScoutHQ and @clampdown19 · Submitted to Google via sitemap the same day, and pinged to Bing and IndexNow.</span>"),
        ("Launch post on <b>@AgentScoutHQ</b> and <b>@clampdown19</b></span>",
         "Launch post on <b>@AgentScoutHQ</b> and <b>@clampdown19</b> · <b>Submitted to Google via sitemap the same day, and pinged to Bing and IndexNow.</b></span>"),
    ]
    for old, new in pairs:
        if old in text and new not in text:
            text = text.replace(old, new)
    bullet = '<li><span class="pkg-chk pkg-chk-fast">⚡</span><span><b>Submitted to Google via sitemap the same day, and pinged to Bing and IndexNow.</b></span></li>'
    # Idempotent: if the indexing bullet is already anywhere in the text,
    # never insert another copy (the old check only looked inside the
    # Launch-post <li>, so every rerun appended a duplicate bullet).
    if "pkg-chk-fast" in text and bullet not in text and "Submitted to Google via sitemap the same day" not in text and "Launch post on X:" in text:
        text = re.sub(
            r'(Launch post on X:</b>.*?</li>)',
            lambda m: m.group(1) + bullet if "Same-day indexing ping" not in m.group(1) else m.group(1),
            text,
            count=1,
            flags=re.S,
        )
    return text


def walk_indexnow():
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "preview", "app", "pagefind")]
        for fn in files:
            if not fn.endswith((".html", ".py", ".json", ".txt", ".md", ".yaml", ".yml")):
                continue
            path = os.path.join(root, fn)
            try:
                s = open(path, encoding="utf-8").read()
            except Exception:
                continue
            n = patch_indexnow(s)
            if n != s:
                open(path, "w", encoding="utf-8").write(n)


def sitemap(extra):
    import build_extras as _X
    day = pt_today().isoformat()
    for u in extra:
        _X.sitemap_append_url(u, day)
    drop = set()
    for u, _ in _X.sitemap_read_union():
        if u.endswith("mcp/link-status.html"):
            drop.add(u)
            continue
        if "/launches/" in u:
            rel = u.split("agentscouthq.com/", 1)[-1]
            path = (rel + "index.html") if rel.endswith("/") else rel
            if not os.path.exists(path):
                drop.add(u)
    if drop:
        by_file = {}
        for loc in drop:
            by_file.setdefault(_X.sitemap_section_for_url(loc) if _X.sitemap_is_index() else "sitemap.xml", []).append(loc)
        for path, locs in by_file.items():
            _X._drop_sitemap_locs(path, set(locs))
        if _X.sitemap_is_index():
            _X.split_sitemap_index()


def llms():
    import build_seo
    build_seo.llms_extra()
    s = open("llms.txt", encoding="utf-8").read()
    before = s
    s = s.replace(
        "tools added each ISO week (Pacific), with server-side upvotes.",
        "tools added each ISO week (Pacific). Closed weeks rank by GitHub stars gained and visitor ratings. Never paid.",
    )
    if s != before:
        open("llms.txt", "w", encoding="utf-8").write(s)
    if "## Launches and status" not in s:
        s += (
            "\n## Launches and status\n\n"
            f"- [How AgentScout started]({B}how-it-started.html): founder-run, mostly automated with AI agents. @clampdown19 (m lk) makes the calls.\n"
            f"- [Weekly launch board]({B}launches/): tools added each ISO week (Pacific). Closed weeks rank by GitHub stars gained and visitor ratings. Never paid.\n"
            f"- [MCP server status]({B}mcp/status/): up, down, and not-yet-checked counts. Updated daily, around 7 AM PT.\n"
            f"- Refunds: {B}refunds.html\n"
            f"- Fast-Track ($15) includes: {BS.FAST_TRACK_INDEX_LINE}\n"
        )
        open("llms.txt", "w", encoding="utf-8").write(s)


def emails(tools):
    os.makedirs("data/outreach", exist_ok=True)
    snippet = (
        '<p>Thank you for your AgentScout listing. If you want to, you can paste this badge on your site or README. '
        'It is optional. Showing it does not change your rank and does not earn a Featured spot.</p>\n'
        '<p><a href="https://agentscouthq.com/tools/{{SLUG}}.html"><img src="https://agentscouthq.com/badges/featured-dark.svg" '
        'alt="Featured on AgentScout" width="220" height="54"></a></p>\n'
        '<pre>&lt;a href="https://agentscouthq.com/tools/{{SLUG}}.html"&gt;&lt;img src="https://agentscouthq.com/badges/featured-dark.svg" alt="Featured on AgentScout" width="220" height="54"&gt;&lt;/a&gt;</pre>\n'
    )
    open("data/outreach/paid-listing-confirmation.html", "w", encoding="utf-8").write(
        "<!doctype html><meta charset=\"utf-8\"><title>Thank you for your AgentScout listing</title>\n"
        "<p>Hi {{NAME}},</p>\n<p>Thank you for the paid AgentScout listing ($15 Fast-Track or above) for {{NAME}}.</p>\n"
        + snippet + "<p>Your page: https://agentscouthq.com/tools/{{SLUG}}.html</p>\n"
    )
    found = closed_rank_week(tools)
    parts = ["<!doctype html><meta charset=\"utf-8\"><title>DRAFT weekly rank badges — do not send until the owner approves</title>",
             "<p>Draft only. Not approved to send. A rank is final only after that Pacific week has ended.</p>",
             f"<p>{e(RANK_NOTE)}</p>"]
    if not found:
        start, end, wid = week_span(pt_today())
        parts.append(f"<p>No final ranks. {e(wid)} ({e(fmt_short(start))}–{e(fmt_day(end))}) is still open, or no eligible week has closed yet.</p>")
    else:
        a, b, wid = found
        frozen = json.load(open(rank_path(wid), encoding="utf-8")) if os.path.exists(rank_path(wid)) else freeze_week(week_tools_unranked(tools, a, b), a, b, wid)
        for item in frozen.get("top") or []:
            i = item["rank"]
            parts.append(f"<h2>#{i} {e(item['name'])}</h2><p>Thank you. Your rank for {e(wid)} is #{i}. The badge is optional and does not change placement.</p>")
            parts.append(f'<p><img src="../../badges/launch/{e(item["slug"])}.svg" alt="Launched on AgentScout, #{i} this week" width="260" height="54"></p>')
    open("data/outreach/weekly-rank-badge-drafts.html", "w", encoding="utf-8").write("\n".join(parts))


def products():
    import build_openapi
    data = json.load(open("api/tools.json", encoding="utf-8"))
    build_openapi.build_commerce_files(data)


def main():
    tools = load_tools()
    m = load_metrics(tools)
    stats_bar(m)
    chrome()
    how_it_started(tools, m)
    extra = launches(tools)
    patch_tool_badges(tools)
    badge_page_note()
    extra += free_tools()
    build_status.write_dashboard(tools)
    insert_launch_pack()
    walk_indexnow()
    emails(tools)
    products()
    llms()
    extra += [B + "how-it-started.html", B + "mcp/status/"]
    sitemap(extra)
    import build_seo_new
    build_seo_new.unify_all_nav_and_footer()
    build_status.write_link_status_forward()
    # TASK-28 fix (pre-existing bug): the local name `products` shadowed the
    # module-level products() called above, so main() crashed with
    # UnboundLocalError before reaching sitemap(). Renamed the local.
    products_json = open("api/products.json", encoding="utf-8").read()
    if "28EfZidhp6lp9l3aDFe7m0f" in products_json or "6oU8wQ4KT4dh0OxeTVe7m0b" in products_json or "5kQ28s1yH5hl8gZ8vxe7m0c" in products_json:
        raise SystemExit("retired checkout is still in products.json")
    if BS.STRIPE_99 not in products_json:
        raise SystemExit("$99 sponsor checkout missing from products.json")
    print("growth build done", len(extra), "urls")


if __name__ == "__main__":
    main()
