#!/usr/bin/env python3
"""Homepage v2 shell: Ask AgentScout, sitewide sponsor, New today feed.

Idempotent. Counts and rows come from the same build data as new.html,
api/home.json, reviews.json and featured.json. Safe to re-run after other
homepage patches.
"""
from __future__ import annotations

import html
import json
import os
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
START = "<!--HOME-V2-START-->"
END = "<!--HOME-V2-END-->"
ASK_START = "<!--ASK-V2-START-->"
ASK_END = "<!--ASK-V2-END-->"
DIR_OLD = "Results for the search and filters at the top of the page."
DIR_NEW = "Results for the search and filters above."
SEARCH_WRAP_OPEN = '<div class="wrap dirsearch">'
SEARCH_WRAP_CLOSE = "</div>"
FEED_N = 24
e = html.escape


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return default


def catslug(name):
    return re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")


def cat_label(name):
    name = str(name or "")
    if name == "browser/computer use":
        return "Browser & computer use"
    if name == "MCP servers":
        return "MCP servers"
    return name[:1].upper() + name[1:] if name else name


def fmt_n(n):
    return f"{int(n):,}"


def fmt_day(iso):
    try:
        return date.fromisoformat(iso).strftime("%b %-d, %Y")
    except Exception:
        return iso or ""


def short(text, n=140):
    text = str(text or "")
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0] + "…"


def logo_src(tool):
    logo = str(tool.get("logo") or "")
    return logo if re.match(r"^(https?://|assets/)", logo, re.I) else ""


def newest(tools):
    return sorted(tools, key=lambda x: (x.get("added") or "", x.get("id") or 0), reverse=True)


def listed_new(tools, hidden):
    rows = []
    for t in tools:
        if not t.get("slug") or t.get("catalog_only") or t.get("seed"):
            continue
        if hidden.get(t["slug"]):
            continue
        rows.append(t)
    return newest(rows)


def hidden_slugs():
    doc = load("data/link_health.json", {})
    bag = doc.get("tools") or {}
    out = {}
    for slug, row in bag.items():
        row = row or {}
        if row.get("resolved_on") or row.get("classification") == "ok":
            continue
        if row.get("hidden_since"):
            out[slug] = 1
    return out


def active_boosts(featured):
    today = datetime.now(PT).date().isoformat()
    out = set()
    for f in featured if isinstance(featured, list) else []:
        if not f.get("paid") or not f.get("slug"):
            continue
        if f.get("expires") and f["expires"] < today:
            continue
        note = str(f.get("note") or "")
        amount = f.get("amount")
        try:
            amount = int(amount) if amount is not None else 15
        except Exception:
            amount = 15
        if amount == 15 or re.search(r"fast-track|launch boost", note, re.I):
            out.add(f["slug"])
    return out


def bay(review):
    if not review or not review.get("count"):
        return 0
    return (review["avg"] * review["count"] + 12) / (review["count"] + 3)


def loved_top(tools, reviews):
    by = {t["slug"]: t for t in tools if t.get("slug")}
    bag = (reviews or {}).get("tools") or {}
    keys = [k for k, v in bag.items() if k in by and v.get("count")]
    keys.sort(key=lambda k: (-bay(bag[k]), -bag[k]["count"], by[k]["name"].lower()))
    return [(i + 1, by[k], bag[k]["count"]) for i, k in enumerate(keys[:10])]


def row_html(tool, boosts):
    href = f'tools/{e(tool["slug"])}.html'
    src = logo_src(tool)
    img = f'<img src="{e(src)}" alt="" width="36" height="36" loading="lazy" decoding="async">' if src else ""
    meta = ""
    if tool["slug"] in boosts:
        meta += '<span class="boost">Launch Boost</span>'
    meta += f'<span class="tag">{e(tool.get("category") or "")}</span><span class="tag">{e(tool.get("pricing") or "")}</span>'
    return (
        f'<a class="fr" href="{href}"><div>{img}</div><div><b>{e(tool.get("name") or "")}</b>'
        f'<small>{e(short(tool.get("description")))}</small><div class="meta">{meta}</div></div></a>'
    )


def lb_html(rows, phone=False):
    items = []
    for rank, tool, count in rows:
        medal = f" lb{rank}" if rank <= 3 else ""
        src = logo_src(tool)
        img = (
            f'<img src="{e(src)}" alt="{e(tool.get("name") or "")} logo" width="28" height="28" loading="lazy" decoding="async">'
            if src
            else ""
        )
        votes = "1 rating" if count == 1 else f"{fmt_n(count)} ratings"
        items.append(
            f'<li class="lbr{medal}"><span class="lbn">{rank}</span><span class="ico sm">{img}</span>'
            f'<a class="lbcopy" href="tools/{e(tool["slug"])}.html"><b>{e(tool.get("name") or "")}</b>'
            f'<span class="lbinfo">{e(tool.get("category") or "")}</span></a>'
            f'<span class="lbvotes">{votes}</span></li>'
        )
    phone_cls = " phoneonly" if phone else ""
    return (
        f'<div class="lbprev{phone_cls}"><h3 class="lbprev-h">Most <span class="hl">loved</span></h3>'
        f'<ol class="lbl">{"".join(items)}</ol>'
        f'<a class="lbprev-more" href="leaderboard/">See full leaderboard</a></div>'
    )


def side_slots():
    data = load("data/side_spots.json", {})
    slots = {row.get("id"): row for row in (data.get("slots") or []) if isinstance(row, dict)}
    return slots


def side_html(slot, phone=False):
    phone_cls = " phoneonly" if phone else ""
    row = side_slots().get(slot) or {}
    sold = bool(row.get("name") and row.get("url"))
    if sold:
        name = e(row.get("name"))
        pitch = e(row.get("pitch") or row.get("description") or "")
        url = e(row.get("url"))
        logo = row.get("logo") or ""
        mark = f'<img src="{e(logo)}" alt="" width="28" height="28">' if logo else f'<span class="sidelogo">{e(slot)}</span>'
        body = (
            f'<article class="sidecard{phone_cls}"><div class="sidetop"><span class="splab">SPONSORED</span>'
            f'<span class="sid">{e(slot)}</span></div><div class="sidebody">{mark}'
            f'<div><b>{name}</b><small>{pitch}</small></div></div>'
            f'<a class="visit" href="{url}" rel="sponsored nofollow noopener noreferrer">Visit</a></article>'
        )
        return body
    # An open Side Spot is omitted on the homepage. Buyers still see the
    # slot on submit.html#tier-sidespot.
    return ""


NEWSLETTER = (
    '<div class="nlcard" id="feed-nl"><h3>Get these in your inbox every week</h3>'
    "<p>AgentScout Weekly: the best new AI agent tools and MCP servers, every Wednesday.</p>"
    '<div class="nlsign" id="nl-email-home-box">'
    '<form class="nlform" data-nlform action="https://agentscout.beehiiv.com/create?utm_source=agentscout" method="post" target="nl-frame-home">'
    '<label class="srl" for="nl-email-home">Email</label>'
    '<input id="nl-email-home" name="email" type="email" required autocomplete="email" inputmode="email" placeholder="Email" maxlength="200">'
    '<input type="hidden" name="sent_from_orchid" value="true">'
    '<input type="hidden" name="utm_source" value="agentscout">'
    '<input type="hidden" name="double_opt" value="false">'
    '<input type="hidden" name="auto_login_enabled" value="true">'
    '<button class="btn primary" type="submit">Subscribe</button></form>'
    '<p class="nlmsg" role="status" aria-live="polite"></p>'
    '<p><a class="nl-fallback" href="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout">Or subscribe on Beehiiv</a></p>'
    '<iframe class="nlframe" name="nl-frame-home" title="Newsletter signup result" hidden></iframe>'
    "</div></div>"
)


ASK_STOP = {"a", "an", "the", "for", "to", "of", "and", "or", "in", "on", "with", "that", "can", "me", "my", "i", "which", "what", "best", "give", "how", "do", "does", "is", "are"}
ASK_EXAMPLE_Q = "Browser agents that test a site"


def _norm(value):
    return re.sub(r"[\s._\-]+", "", str(value or "").lower())


def _ask_score(tool, question):
    if not question:
        return 1
    nq = _norm(question)
    words = [w for w in re.split(r"[^a-z0-9]+", question.lower()) if w and w not in ASK_STOP and len(w) > 1]
    name = _norm(tool.get("name"))
    slug = _norm(tool.get("slug"))
    if name == nq or slug == nq:
        return 1000
    if nq and name.startswith(nq):
        return 800 - len(name)
    if nq and (nq in name or nq in slug):
        return 600 - len(name)
    tags = _norm(" ".join([str(tool.get("category") or "")] + list(tool.get("use_cases") or [])))
    desc = _norm(" ".join(str(tool.get(k) or "") for k in ("description", "pricing", "pricing_detail", "audience")))
    if nq and nq in tags:
        return 300
    if nq and nq in desc:
        return 200
    text = " ".join(
        str(tool.get(k) or "")
        for k in ("name", "slug", "description", "category", "pricing", "pricing_detail", "audience")
    )
    text = (text + " " + " ".join(tool.get("use_cases") or [])).lower()
    if not words:
        return 0
    hits = sum(1 for word in words if re.search(r"(?:^|[^a-z0-9])" + re.escape(word) + r"(?:$|[^a-z0-9])", text))
    if not hits:
        return 0
    coverage = hits / len(words)
    if coverage < 0.5 and hits < 2:
        return 0
    return round(40 + coverage * 160 + hits * 8)


def ask_example_tools(question=ASK_EXAMPLE_Q, limit=4):
    """Top real listings for the default Ask chip. Same ranking the homepage uses."""
    tools = load("tools.json", [])
    if isinstance(tools, dict):
        tools = tools.get("tools") or []
    hidden = hidden_slugs()
    pool = [t for t in tools if isinstance(t, dict) and t.get("slug") and t["slug"] not in hidden]
    words = [w for w in re.split(r"[^a-z0-9]+", question.lower()) if w and w not in ASK_STOP and len(w) > 1]
    df = {}
    for word in words:
        df[word] = sum(
            1
            for tool in pool
            if re.search(
                r"(?:^|[^a-z0-9])" + re.escape(word) + r"(?:$|[^a-z0-9])",
                " ".join(
                    str(tool.get(k) or "")
                    for k in ("name", "slug", "description", "category", "pricing", "pricing_detail", "audience")
                ).lower()
                + " "
                + " ".join(tool.get("use_cases") or []).lower(),
            )
        )
    present = sorted((w for w in words if df.get(w)), key=lambda w: (df[w], -len(w)))
    generic = {"agent", "agents", "tool", "tools", "open", "source", "server", "servers"}
    distinctive = [w for w in present if w not in generic]
    required = (distinctive or present or [""])[0]
    ranked = []
    for tool in pool:
        score = _ask_score(tool, question)
        if score <= 0:
            continue
        text = " ".join(
            str(tool.get(k) or "")
            for k in ("name", "slug", "description", "category", "pricing", "pricing_detail", "audience")
        ).lower() + " " + " ".join(tool.get("use_cases") or []).lower()
        if required and not re.search(r"(?:^|[^a-z0-9])" + re.escape(required) + r"(?:$|[^a-z0-9])", text):
            continue
        for word in words:
            if df.get(word) and re.search(r"(?:^|[^a-z0-9])" + re.escape(word) + r"(?:$|[^a-z0-9])", text):
                score += round(40 * __import__("math").log((len(pool) + 1) / df[word]))
        category = str(tool.get("category") or "").lower()
        if any(word in category for word in distinctive):
            score += 120
        ranked.append((score, tool.get("added") or "", tool))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in ranked[:limit]]


def ask_card_html(tool):
    href = f'tools/{e(tool.get("slug"))}.html'
    logo = logo_src(tool)
    img = (
        f'<span class="ico sm"><img src="{e(logo)}" alt="" width="28" height="28" loading="lazy"></span>'
        if logo
        else "<span></span>"
    )
    return (
        f'<a class="ac" href="{href}">{img}<div><b>{e(tool.get("name"))}</b></div>'
        f'<span class="tag">{e(tool.get("pricing") or "")}</span></a>'
    )


def ask_example_html():
    tools = ask_example_tools()
    if len(tools) < 4:
        return '<div class="ans" id="ask-ans" hidden></div>'
    cites = "".join(
        f'<b>{e(tool.get("name"))}</b><span class="cite">{i}</span>'
        + (", " if i < 3 else ", and " if i == 3 else ".")
        for i, tool in enumerate(tools, 1)
    )
    cards = "".join(ask_card_html(tool) for tool in tools)
    return (
        '<div class="ans" id="ask-ans">'
        '<p class="ans-k">Example answer</p>'
        f"<p>For this example, the directory matches are {cites}</p>"
        f'<div class="ans-cards">{cards}</div>'
        '<a class="browse-all" href="#directory">Or browse all tools →</a>'
        "</div>"
    )


def ask_html():
    chips = [
        ("Browser agents that test a site", True),
        ("Best MCP servers for coding", False),
        ("Open-source voice agents", False),
        ("Tools that give an agent memory", False),
    ]
    chip_html = "".join(
        f'<button type="button" class="{"on" if on else ""}" data-q="{e(label)}">{e(label)}</button>'
        for label, on in chips
    )
    return (
        f"{ASK_START}<div class=\"ask r3\" id=\"ask-agentscout\">"
        '<p class="ask-label" aria-hidden="true"><span class="ask-wordmark"><span class="aw-ask">Ask</span> <span class="aw-agent">Agent</span><span class="aw-scout">Scout</span></span></p>'
        '<form class="ask-box" id="ask-form" role="search" aria-label="Ask AgentScout" action="./" method="get">'
        '<label class="srl" for="ask-q">Ask AgentScout</label>'
        '<input id="ask-q" name="q" type="search" maxlength="300" placeholder="Which browser agents can test a website for me?" autocomplete="off" enterkeyhint="search">'
        '<button class="ask-go" type="submit" aria-label="Ask">↑</button></form>'
        f'<div class="ask-chips">{chip_html}</div>'
        f"{ask_example_html()}"
        '<noscript><p class="ask-load"><a href="./#directory">Search the directory</a></p></noscript>'
        f"</div>{ASK_END}"
    )


def sponsor_html(bar):
    """Placeholder for the existing homepage $99 sponsor card.

    build_featured.place_home_sponsor() fills this with the same spon_card()
    markup, data source, Sponsored label, and link the homepage already used.
    An empty slot is the existing unsold state.
    """
    return "<!--HOME-SPONSOR-START--><!--HOME-SPONSOR-END-->"


def cats_html(home, metrics):
    cats = (home or {}).get("categories") or []
    n = (metrics or {}).get("categories_count") or (home or {}).get("categories_count") or len(cats)
    links = []
    for c in cats[:10]:
        links.append(
            f'<a href="categories/{catslug(c.get("name"))}.html"><span>{e(cat_label(c.get("name")))}</span>'
            f'<b>{fmt_n(c.get("count") or 0)}</b></a>'
        )
    return (
        '<aside class="feedcats" id="feedcats"><h3>Categories</h3>'
        + "".join(links)
        + f'<a class="allc" href="categories/">All <span data-live-cats>{fmt_n(n)}</span> categories →</a></aside>'
    )


def feed_html(tools, featured, reviews, home, metrics, bar):
    hidden = hidden_slugs()
    boosts = active_boosts(featured)
    rows = listed_new(tools, hidden)[:FEED_N]
    loved = loved_top(tools, reviews)
    stats = (home or {}).get("stats") or {}
    day = stats.get("last") or ""
    added = stats.get("lastN") or stats.get("today") or 0
    sub = f"The newest AI agent tools and MCP servers, from {fmt_day(day)}. {fmt_n(added)} added that day."
    chips = [
        ("latest", "Latest", True),
        ("mcp", "MCP servers", False),
        ("coding", "Coding", False),
        ("browser", "Browser agents", False),
        ("voice", "Voice", False),
        ("video", "Video", False),
    ]
    chip_html = "".join(
        f'<button type="button" class="{"on" if on else ""}" data-chip="{key}">{label}</button>'
        for key, label, on in chips
    )
    feed = []
    for i, tool in enumerate(rows):
        feed.append(row_html(tool, boosts))
        if i == 5:
            feed.append(lb_html(loved, phone=True))
            feed.append(side_html("S1", phone=True))
            feed.append(side_html("S2", phone=True))
    side = (
        '<aside class="feedside" id="feedside">'
        f'<div id="feedside-lb">{lb_html(loved)}</div>'
        + side_html("S1")
        + side_html("S2")
        + '<p class="ranknote">Our rankings are never paid, and sponsored spots are always labeled.</p>'
        + "</aside>"
    )
    return (
        sponsor_html(bar)
        + '<section class="r3sec r3" id="new-today"><div class="wrap3">'
        + '<h2>New <span class="hl">today</span></h2>'
        + f'<p class="sub" id="new-today-sub">{e(sub)}</p>'
        + f'<div class="feed-chips">{chip_html}</div>'
        + '<div class="feedlay">'
        + cats_html(home, metrics)
        + '<div class="feedbox"><div class="feedhead"><span>Newest first</span>'
        + f'<span id="feed-updated">Updated {e(fmt_day(day))}</span></div>'
        + f'<div id="feed-rows">{"".join(feed)}</div></div>'
        + side
        + "</div>"
        + '<p class="ranknote phoneonly">Our rankings are never paid, and sponsored spots are always labeled.</p>'
        + '<div class="seeall"><a href="new.html">See all new tools →</a></div>'
        + "</div></section>"
    )


def ensure_assets(page):
    page = re.sub(r'home-v2\.css\?v=\d+', 'home-v2.css?v=202612312600', page)
    page = re.sub(r'home-v2\.js\?v=\d+', 'home-v2.js?v=202612312400', page)
    if 'href="home-v2.css' not in page:
        needle = '<link rel="stylesheet" href="home-mobile.css?v='
        if needle in page:
            page = page.replace(
                needle,
                '<link rel="stylesheet" href="home-v2.css?v=202612312600">' + needle,
                1,
            )
        else:
            page = page.replace(
                "</head>",
                '<link rel="stylesheet" href="home-v2.css?v=202612312600"></head>',
                1,
            )
    if "home-v2.js" not in page:
        page = page.replace("</body>", '<script src="home-v2.js?v=202612312400" defer></script></body>', 1)
    if '<body class="home">' in page:
        page = page.replace('<body class="home">', '<body class="home home-v2">', 1)
    elif 'class="home home-v2"' not in page and 'class="home"' in page:
        page = page.replace('class="home"', 'class="home home-v2"', 1)
    return page


def place_directory_search(page):
    """Put search, filters, and Directory results directly after the New today feed."""
    start = page.find(SEARCH_WRAP_OPEN)
    if start < 0:
        match = re.search(r'<form class="spanel" id="spanel".*?</form>', page, flags=re.S)
        if not match:
            raise SystemExit("homepage search form missing")
        form = match.group(0)
        page = page[: match.start()] + page[match.end() :]
        page = re.sub(r'<div class="wrap dirsearch">\s*</div>', "", page)
        start = -1
        search = SEARCH_WRAP_OPEN + form + SEARCH_WRAP_CLOSE
    else:
        form_end = page.find("</form>", start)
        if form_end < 0:
            raise SystemExit("homepage search form missing")
        end = page.find(SEARCH_WRAP_CLOSE, form_end)
        if end < 0:
            raise SystemExit("homepage search wrapper missing")
        end += len(SEARCH_WRAP_CLOSE)
        search = page[start:end]
        page = page[:start] + page[end:]
    dir_start = page.find('<section id="directory"')
    about = page.find('<section class="band" id="about-directory"')
    if dir_start < 0 or about < 0:
        raise SystemExit("homepage directory block missing")
    about_end = page.find("</section>", about)
    if about_end < 0:
        raise SystemExit("homepage about-directory block missing")
    about_end += len("</section>")
    faq = page.find('<script type="application/ld+json">', about_end)
    if faq == about_end or (faq > about_end and page[about_end:faq].strip() == ""):
        faq_end = page.find("</script>", faq)
        if faq_end > 0:
            about_end = faq_end + len("</script>")
    directory = page[dir_start:about_end]
    page = page[:dir_start] + page[about_end:]
    marker = "<!--HOME-V2-END-->"
    if marker not in page:
        raise SystemExit("homepage feed marker missing")
    page = page.replace(marker, marker + search + directory, 1)
    page = page.replace(DIR_OLD, DIR_NEW)
    return page


def apply(page_path="index.html"):
    if not os.path.exists(page_path):
        return False
    page = open(page_path, encoding="utf-8").read()
    tools = load("tools.json", [])
    featured = load("featured.json", [])
    reviews = load("reviews.json", {})
    home = load("api/home.json", {})
    metrics = load("api/metrics.json", {})
    bar = load("data/sponsor_bar.json", {})
    page = ensure_assets(page)
    if 'class="wrap hero-v2wrap"' not in page:
        page = page.replace('<header class="hero"><div class="wrap">', '<header class="hero"><div class="wrap hero-v2wrap">', 1)
    ask = ask_html()
    if ASK_START in page and ASK_END in page:
        page = re.sub(re.escape(ASK_START) + r".*?" + re.escape(ASK_END), ask, page, count=1, flags=re.S)
    else:
        marker = "<!--/hero-stats--></div>"
        if marker not in page:
            raise SystemExit("homepage hero-stats marker missing")
        page = page.replace(marker, marker + ask, 1)
    # Close the hero wrap after Ask, then place the feed before the remaining
    # hero shortcuts. Search and Directory results are moved under the feed
    # after that block exists. Tests require </header> immediately before Services.
    if START not in page:
        if ASK_END not in page:
            raise SystemExit("homepage ask marker missing")
        # Today's homepage keeps the search form between the hero stats and the
        # browse shortcuts. Close the hero after Ask either way; the search
        # form is moved under the New today feed later.
        if ASK_END + "</div>" in page:
            page = page.replace(ASK_END + "</div>", ASK_END + "</div>" + START + END, 1)
        else:
            page = page.replace(ASK_END, ASK_END + "</div>" + START + END, 1)
    block = START + feed_html(tools, featured, reviews, home, metrics, bar) + END
    page = re.sub(re.escape(START) + r".*?" + re.escape(END), block, page, count=1, flags=re.S)
    page = place_directory_search(page)
    # New today replaces Recently added. A rebuild that starts from main's
    # homepage can still contain that section, so drop it on the last write.
    page = re.sub(r"<!--RECENT-START-->.*?<!--RECENT-END-->", "", page, flags=re.S)
    page = re.sub(r'<section id="recent"[^>]*>.*?</section>\s*(?:<script>.*?</script>)?', "", page, count=1, flags=re.S)
    open(page_path, "w", encoding="utf-8").write(page)
    import build_featured
    build_featured.place_home_sponsor(page_path)
    # Last homepage write. A main merge can leave main's package FAQ and
    # comparison table in place if the earlier stampers did not run again.
    import build_seo_new
    build_seo_new.restamp_home_packages(page_path)
    import build_ci
    build_ci.refresh_free_listing()
    return True


if __name__ == "__main__":
    print("changed" if apply() else "no change")
