#!/usr/bin/env python3
"""Checks for build_sponsor_stats.py: only the marked boxes change, a second run changes nothing, a missing source keeps the old value."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import build_sponsor_stats as b

FAQ = ("As of Dec 4, 2026, Cloudflare shows about 300 visits a day, with a 7-day average of about 318. "
       "Google Analytics shows fewer people, about 24 to 31 a day. Combined X followers are 2,153, "
       "almost all on @clampdown19 (2,135); @AgentScoutHQ has 18. That day, almost all visits were direct, "
       "and none came from Google.")
PAGE = '''<html><body><p>Keep me. $99 <a href="https://buy.stripe.com/x">Pay</a></p>
<div class="metrics">
<div class="metric" data-stat="visits"><b>old</b><span>old</span></div>
<div class="metric" data-stat="followers"><b>old</b><span>old</span></div>
<div class="metric" data-stat="tools"><b>old</b><span>old</span></div>
<div class="metric" data-stat="mcp"><b>old</b><span>old</span></div>
<div class="metric" data-stat="pages"><b>old</b><span>old</span></div>
</div><p class="source">dated <span data-stat="asof">old</span>. Keep this wording.</p>
<p class="faq">''' + FAQ + '''</p>
<script type="application/ld+json">{"text": "''' + FAQ + '''"}</script>
<p>Tail</p></body></html>'''
STATE = {"followers": {"clampdown19": 10, "agentscouthq": 2, "as_of": "2026-12-01T09:00:00-08:00"},
         "mcp_live": {"count": 5, "as_of": "2026-12-01"}, "visits": {"avg7": 400, "as_of": "2026-12-01"}}

def _real_page():
    """sponsor.html is unpublished; /sponsor.html redirects to submit.html."""
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    assert not os.path.exists(os.path.join(root, "sponsor.html"))
    redirects = open(os.path.join(root, "_redirects"), encoding="utf-8").read()
    assert "/sponsor.html /submit.html 301" in redirects
    return open(os.path.join(root, "submit.html"), encoding="utf-8").read()

def run():
    real = _real_page()
    d = tempfile.mkdtemp(); os.chdir(d); os.makedirs("data", exist_ok=True)
    b.PERSIST_REQUIRE_FRESH = False  # fixtures use December 2026 dates
    open("submit.html", "w").write(PAGE)
    json.dump(STATE, open("sponsor_page_stats.json", "w"))
    open("sitemap.xml", "w").write("<urlset>" + "".join(f"<url><loc>https://x/tools/t{i}.html</loc></url>" for i in range(4)) + "<url><loc>https://x/</loc></url></urlset>")
    json.dump({"catalog": {"live": 3, "mcp_last_checked": "2026-12-02 04:00"}}, open("status.json", "w"))
    tools = [{"category": "MCP servers"}, {"category": "MCP servers"}, {"category": "x"}, {"category": "x"}]
    b.FEED = os.path.join(d, "feed.json"); b.TRACKERS = ()
    b.DAILY_DIR = os.path.join(d, "no-daily-traffic")  # box notes must not leak into the feed tests
    b.PAGE = "submit.html"
    # 1. no feed and no tracker: visits and followers keep their old values and dates
    assert b.refresh(tools); s = open("submit.html").read()
    assert "About 400" in s and "average about 400, as of Dec 1, 2026" in s, s  # traffic as_of is the visits date
    assert "@clampdown19 10 and @AgentScoutHQ 2, as of Dec 2, 2026." in s
    assert "<b>2</b><span>MCP servers tracked; 3 were live, as of Dec 2, 2026.</span>" in s
    assert "<b>4</b><span>tools in the directory (4 tool pages in the sitemap), as of Dec 2, 2026.</span>" in s
    assert "<b>5</b><span>pages in the sitemap, as of Dec 2, 2026.</span>" in s
    assert "NaN" not in s and "None" not in s and "subscriber" not in s
    # CG-211 follow-up: the FAQ answer (visible + JSON-LD) now follows the same visits and follower numbers
    assert s.count("As of Dec 2, 2026, Cloudflare shows about 400 visits a day, with a 7-day average of about 400.") == 2, s[s.find("How much traffic"):][:600]
    assert s.count("Combined X followers are 12, almost all on @clampdown19 (10); @AgentScoutHQ has 2.") == 2
    # 2. a fresh feed updates visits (exact 7-day average headline)
    json.dump({"visits_7d_total": 2286, "days": 7, "as_of": "2026-12-04"}, open(b.FEED, "w"))
    b.refresh(tools); s = open("submit.html").read()
    assert "About 327" in s and "average about 327, as of Dec 4, 2026" in s and 'data-stat="asof">Dec 4, 2026<' in s
    assert s.count("As of Dec 4, 2026, Cloudflare shows about 327 visits a day, with a 7-day average of about 327.") == 2
    assert "about 300 visits" not in s and "about 318" not in s and FAQ not in s
    assert s.count("At about 300 visits a day, that is roughly 2,100 visits in a week") == 0
    assert s.count("At about 327 visits a day, that is roughly 2,289 visits in a week") <= 1
    # 3. idempotent
    before = open("submit.html").read(), open("sponsor_page_stats.json").read()
    assert b.refresh(tools) is False
    assert before == (open("submit.html").read(), open("sponsor_page_stats.json").read())
    # 4. an older feed never overwrites a newer value; a bad feed fails loudly (TASK-41 guard)
    json.dump({"visits_7d_total": 1, "as_of": "2026-11-01"}, open(b.FEED, "w")); b.refresh(tools)
    json.dump({"visits_7d_total": "x", "as_of": "bad"}, open(b.FEED, "w"))
    try:
        b.refresh(tools); raise AssertionError("invalid feed must raise")
    except (RuntimeError, SystemExit):
        pass
    assert "average about 327" in open("submit.html").read()
    # 5. nothing outside the marked boxes changed
    s = open("submit.html").read()
    for keep in ('<p>Keep me. $99 <a href="https://buy.stripe.com/x">Pay</a></p>', "Keep this wording.</p>", "<p>Tail</p>"):
        assert keep in s
    assert "submit.html" in real or 'id="tier-free"' in real
    # 6. a page without markers is left alone
    if os.path.exists(b.FEED):
        os.remove(b.FEED)
    open("submit.html", "w").write("<html>old page</html>"); assert b.refresh(tools) is False
    # 7. CG-211: the evening daily-traffic notes feed the visits box; the values are saved in the repo state file,
    #    so a later run without /workspace/notes (CI) keeps them.
    daily = os.path.join(d, "daily"); os.makedirs(daily)
    notes = {
        "2026-12-03": "# 2026-12-03\nCloudflare RUM: 496 visits / 599 page views. Yesterday: 382 visits / 579 views.",
        "2026-12-04": "Today: 270 visits / 308 page views. Yesterday Dec 3 (full): 689 visits / 792 views.",
        "2026-12-05": "Today: 175 visits. Yesterday Dec 4 (full): 308 visits / 385 views.",
        "2026-12-06": "Today so far: 326 page views, 156 visits. Yesterday (Dec 5 PT): 317 PV, 220 visits.",
        "2026-12-09": "Today so far: 650 page loads, 517 visits. Yesterday (Dec 8 PT): 256 page loads, 190 visits.\n"
                      "Daily visits Dec 2-9: 382, 689, 308, 220, 188, 220, 190, 517.",
        "2026-12-10": "Today PT: 230 visits, 327 page views. Yesterday PT: 545 visits, 694 views. 7-day: 1,901 visits.",
    }
    for k, v in notes.items():
        open(os.path.join(daily, k + ".md"), "w").write(v)
    open("submit.html", "w").write(PAGE)
    json.dump(STATE, open("sponsor_page_stats.json", "w"))
    if os.path.exists(b.FEED):
        os.remove(b.FEED)
    b.DAILY_DIR = daily
    got = b._from_daily()
    assert got == {"avg7": 337, "daily": 545, "as_of": "2026-12-09", "note_day": "2026-12-10"}, got
    b.refresh(tools); s = open("submit.html").read()
    want = '<b>About 337</b><span>visits a day (Cloudflare). 545 visits on Dec 9, 2026; 7-day average about 337, as of Dec 9, 2026.</span>'
    assert want in s and 'data-stat="asof">Dec 9, 2026<' in s, s
    assert json.load(open("sponsor_page_stats.json"))["visits"] == {"avg7": 337, "daily": 545, "as_of": "2026-12-09"}
    assert b.refresh(tools) is False
    b.DAILY_DIR = os.path.join(d, "no-daily-traffic")
    assert b.refresh(tools) is False and want in open("submit.html").read(), "no notes dir: keep the saved values"
    # an older manual feed never overrides the newer saved daily-note values
    json.dump({"visits_7d_total": 2286, "days": 7, "as_of": "2026-12-04"}, open(b.FEED, "w"))
    b.refresh(tools); assert want in open("submit.html").read()
    # a note with a gap in the 7 full days is not used (nothing estimated)
    b.DAILY_DIR = daily
    os.remove(os.path.join(daily, "2026-12-06.md"))  # Dec 5 still comes from the Dec 9 per-day list
    assert b._from_daily()["daily"] == 545
    open(os.path.join(daily, "2026-12-09.md"), "w").write("Yesterday (Dec 8 PT): 256 page loads, 190 visits.")
    os.remove(os.path.join(daily, "2026-12-05.md"))  # now Dec 4 is missing from the window
    assert b._from_daily() is None
    # 8. CG-211 follow-up: submit.html compact block sits right above the newsletter card and follows the saved state
    sub = ('<html><body><h1>Submit your AI agent tool</h1><p class="lede">Intro.</p><script id="submit-paint">void 0</script>'
           '<!--nl:inline--><aside class="nlin">AgentScout Weekly</aside><!--/nl:inline--><div id="spkg-block">packages</div>'
           '<form id="sf">free form</form></body></html>')
    open("submit.html", "w").write(sub)
    json.dump({"visits": {"avg7": 337, "daily": 545, "as_of": "2026-12-09"},
               "followers": {"clampdown19": 2164, "agentscouthq": 18, "as_of": "2026-12-11T01:00:00-08:00"}},
              open("sponsor_page_stats.json", "w"))
    assert b.refresh_submit(tools)
    s = open("submit.html").read()
    assert s.index('Intro.</p>') < s.index("<!--submit-stats-->") < s.index("<!--nl:inline-->"), s
    assert "545 visits on Dec 9, 2026; 7-day average about 337, as of Dec 9, 2026." in s  # traffic as_of stays the visits date
    assert "<b>2,182</b><span>combined X followers" in s
    assert "Traffic figures are measured via Cloudflare Web Analytics (updated <span data-submit-stat=\"asof\">Dec 9, 2026</span>)" in s
    assert '<form id="sf">free form</form>' in s and '<div id="spkg-block">packages</div>' in s
    assert b.refresh_submit(tools) is False and open("submit.html").read().count("<!--submit-stats-->") == 1
    # 9. menu drawer line under the Sponsor button, idempotent, keeps relative prefixes
    os.makedirs("tools", exist_ok=True)
    menu = '<div class="mcta-acts"><a class="btn primary" href="{p}submit.html">Pricing</a></div></div>'
    open("index.html", "w").write(menu.format(p=""))
    open("tools/x.html", "w").write(menu.format(p="../"))
    assert b.refresh_menu() == 2
    assert '<a class="btn primary" href="../submit.html">Pricing</a></div><p class="mcta-stats" data-menu-stats' in open("tools/x.html").read()
    assert "~337 visits/day (7-day avg) \u00b7 2,182 X followers</p>" in open("index.html").read()
    assert b.refresh_menu() == 0 and open("index.html").read().count("data-menu-stats") == 1
    # 10. CG-216: the 4 AM feed carries "daily" (yesterday's finished full PT day) and beats the older evening note.
    import subprocess
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sponsor_stats.py")
    env = dict(os.environ, SPONSOR_VISITS_FEED=b.FEED)
    r = subprocess.run([sys.executable, script, "--visits-7d", "1970", "--daily", "299", "--as-of", "2026-12-10"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.load(open(b.FEED)) == {"visits_7d_total": 1970, "days": 7, "as_of": "2026-12-10", "source": "Cloudflare Web Analytics", "daily": 299}
    # backward compatible: without --daily the feed has no "daily" key
    r = subprocess.run([sys.executable, script, "--visits-7d", "1970", "--as-of", "2026-12-10"], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "daily" not in json.load(open(b.FEED)), r.stderr
    # a non-positive --daily is refused and nothing is written
    before = open(b.FEED).read()
    r = subprocess.run([sys.executable, script, "--visits-7d", "1970", "--daily", "0", "--as-of", "2026-12-10"], env=env, capture_output=True, text=True)
    assert r.returncode != 0 and open(b.FEED).read() == before
    # the newest evening note is dated Dec 10 and gives Dec 9 (545); the Dec 10 feed with daily is newer and wins
    b.DAILY_DIR = daily
    open(os.path.join(daily, "2026-12-05.md"), "w").write(notes["2026-12-05"])
    open(os.path.join(daily, "2026-12-09.md"), "w").write(notes["2026-12-09"])
    assert b._from_daily()["as_of"] == "2026-12-09"
    json.dump({"visits_7d_total": 1970, "days": 7, "as_of": "2026-12-10", "daily": 299}, open(b.FEED, "w"))
    assert b._visits({}) == {"avg7": 281, "daily": 299, "as_of": "2026-12-10"}, b._visits({})
    open("submit.html", "w").write(PAGE)
    json.dump({"visits": {"avg7": 337, "daily": 545, "as_of": "2026-12-09"}}, open("sponsor_page_stats.json", "w"))
    b.refresh(tools); s = open("submit.html").read()
    assert "299 visits on Dec 10, 2026; 7-day average about 281, as of Dec 10, 2026." in s and 'data-stat="asof">Dec 10, 2026<' in s, s
    assert json.load(open("sponsor_page_stats.json"))["visits"] == {"avg7": 281, "daily": 299, "as_of": "2026-12-10"}
    # a feed without daily still works (no "visits on" sentence), and on a tie the evening note still wins
    json.dump({"visits_7d_total": 1970, "days": 7, "as_of": "2026-12-11"}, open(b.FEED, "w"))
    assert b._visits({}) == {"avg7": 281, "as_of": "2026-12-11"}
    json.dump({"visits_7d_total": 1970, "days": 7, "as_of": "2026-12-09", "daily": 1}, open(b.FEED, "w"))
    assert b._visits({}) == {"avg7": 337, "daily": 545, "as_of": "2026-12-09"}, b._visits({})
    # 11. TASK-42: stale feed (failed Cloudflare pull, old file never rewritten) fails loudly
    from datetime import date as _date
    json.dump({"visits": {"avg7": 313, "daily": 267, "as_of": "2026-12-15"}},
              open("sponsor_page_stats.json", "w"))
    json.dump({"visits_7d_total": 2188, "days": 7, "as_of": "2026-12-15", "daily": 267}, open(b.FEED, "w"))
    try:
        b.check_visits_guard(today=_date(2026, 12, 17), require_fresh=True)
        raise AssertionError("stale feed must raise")
    except RuntimeError as e:
        assert "stale" in str(e) and "2026-12-15" in str(e), e
    # fresh feed (yesterday) passes the freshness check; state already matches it
    json.dump({"visits_7d_total": 2163, "days": 7, "as_of": "2026-12-16", "daily": 520}, open(b.FEED, "w"))
    json.dump({"visits": {"avg7": 309, "daily": 520, "as_of": "2026-12-16"}},
              open("sponsor_page_stats.json", "w"))
    assert b.check_visits_guard(today=_date(2026, 12, 17), require_fresh=True)
    # missing feed: fine by default (CI), loud when required (4 AM routine)
    os.remove(b.FEED)
    assert b.check_visits_guard(today=_date(2026, 12, 17), require_fresh=True)
    try:
        b.check_visits_guard(require_feed=True)
        raise AssertionError("missing required feed must raise")
    except RuntimeError as e:
        assert "missing" in str(e), e
    # 12. TASK-51: visits_30d ingested from the feed, persisted with its as-of, hero prefers newer
    os.makedirs("data", exist_ok=True)
    json.dump({"as_of": "2026-12-16", "visits_30d": 14200}, open("data/cloudflare_traffic.json", "w"))
    json.dump({"visits_7d_total": 2485, "days": 7, "as_of": "2026-12-18", "daily": 274, "visits_30d": 15100},
              open(b.FEED, "w"))
    b.DAILY_DIR = os.path.join(d, "no-daily-traffic")
    assert b._visits({}) == {"avg7": 355, "daily": 274, "as_of": "2026-12-18",
                             "visits_30d": 15100, "visits_30d_as_of": "2026-12-18"}, b._visits({})
    json.dump({"visits": {"avg7": 355, "daily": 274, "as_of": "2026-12-18"}}, open("sponsor_page_stats.json", "w"))
    open("submit.html", "w").write(PAGE); b.refresh(tools)
    saved = json.load(open("sponsor_page_stats.json"))["visits"]
    assert saved["visits_30d"] == 15100 and saved["visits_30d_as_of"] == "2026-12-18", saved
    assert b.check_visits_guard()  # written state matches the feed: no stuck-stat alarm
    hero = b.hero_card({"visits": saved, "followers": {"clampdown19": 2178, "agentscouthq": 20}})
    assert "15,100" in hero and "14,200" not in hero, hero  # newer saved value beats the static file
    # fallback: no saved/feed 30-day value -> static file; a newer static file also wins
    assert b.visits_30d({"visits": {"avg7": 355, "as_of": "2026-12-18"}}) == 15100  # feed still present
    os.remove(b.FEED)
    assert b.visits_30d({"visits": {"avg7": 355, "as_of": "2026-12-18"}}) == 14200
    assert b.visits_30d({"visits": saved}) == 15100
    json.dump({"as_of": "2026-12-19", "visits_30d": 15400}, open("data/cloudflare_traffic.json", "w"))
    assert b.visits_30d({"visits": saved}) == 15400
    # anti-stale: zero/undated feed values never overwrite the saved 30-day total
    json.dump({"visits_7d_total": 2485, "days": 7, "as_of": "2026-12-19", "visits_30d": 0}, open(b.FEED, "w"))
    assert b._visits({"visits": saved})["visits_30d"] == 15100
    # guard: feed carries a newer 30-day total the saved state lacks -> loud failure
    json.dump({"visits_7d_total": 2485, "days": 7, "as_of": "2026-12-19", "visits_30d": 15400}, open(b.FEED, "w"))
    json.dump({"visits": dict(saved, as_of="2026-12-19")}, open("sponsor_page_stats.json", "w"))
    try:
        b.check_visits_guard()
        raise AssertionError("unwritten visits_30d must raise")
    except RuntimeError as e:
        assert "visits_30d" in str(e), e
    # 13. TASK-53: submit shows all 5 sponsor cards; amounts/dates synced Dec 19 across pages
    os.remove(b.FEED)
    json.dump({"as_of": "2026-12-16", "visits_30d": 14200}, open("data/cloudflare_traffic.json", "w"))
    json.dump({"visits": {"avg7": 355, "daily": 274, "as_of": "2026-12-18", "visits_30d": 14840, "visits_30d_as_of": "2026-12-18"},
               "followers": {"clampdown19": 2178, "agentscouthq": 20, "as_of": "2026-12-19T05:03:20-08:00"},
               "mcp_live": {"count": 3252, "as_of": "2026-12-19"}}, open("sponsor_page_stats.json", "w"))
    open("sitemap.xml", "w").write("<urlset>" + "".join(f"<url><loc>https://x/tools/t{i}.html</loc></url>" for i in range(6519)) + "".join(f"<url><loc>https://x/p{i}.html</loc></url>" for i in range(7424 - 6519)) + "</urlset>")
    json.dump({"catalog": {"live": 3252, "mcp_last_checked": "2026-12-19 04:00"}}, open("status.json", "w"))
    big = [{"category": "MCP servers"}] * 3285 + [{}] * (6520 - 3285)
    block = b.submit_block(big, json.load(open("sponsor_page_stats.json")))
    assert block.count('class="metric" data-submit-stat=') == 5, block
    for want in ("About 355", "14,840 visits in the last 30 days, as of Dec 18, 2026", "<b>2,198</b>", "<b>6,520</b>",
                 "<b>3,285</b>", "3,252 were live, as of Dec 19, 2026", "<b>7,424</b>",
                 'data-submit-stat="asof">Dec 18, 2026<'):
        assert want in block, (want, block)
    assert "14,840 visits in the last 30 days, as of Dec 18, 2026" in block
    assert "repeat(auto-fit,minmax(150px,1fr))" in block
    out, asof, _ = b.boxes(big, json.load(open("sponsor_page_stats.json")))
    assert asof == "Dec 19, 2026" and list(out) == ["visits", "followers", "tools", "mcp", "pages"]
    assert out["visits"][1].endswith("as of Dec 18, 2026."), out
    assert all(note.endswith("as of Dec 19, 2026.") for key, (_, note) in out.items() if key != "visits"), out
    hero = b.hero_card(json.load(open("sponsor_page_stats.json")))
    assert "14,840" in hero and "Updated daily \u00b7 as of Dec 18, 2026" in hero, hero
    # 14. submit.html is unpublished: refresh still writes state, and the repo feed is the CI fallback
    if os.path.exists("submit.html"):
        os.remove("submit.html")
    json.dump({"visits": {"avg7": 528, "daily": 523, "as_of": "2026-12-26", "visits_30d": 10890, "visits_30d_as_of": "2026-12-26"},
               "followers": {"clampdown19": 2195, "agentscouthq": 22, "as_of": "2026-12-27T09:13:38-08:00"}},
              open("sponsor_page_stats.json", "w"))
    b.FEED = "/workspace/data/sponsor-visits.json"
    os.makedirs("data", exist_ok=True)
    json.dump({"visits_7d_total": 3952, "days": 7, "as_of": "2026-12-27", "daily": 593, "visits_30d": 11290},
              open("data/sponsor-visits.json", "w"))
    json.dump({"current": {"clampdown19_followers": 2192, "agentscouthq_followers": 22,
                           "x_followers_fetched_at": "2026-12-28T04:35:25-0800", "as_of": "2026-12-28"}},
              open("data/30-day-sprint-tracker.json", "w"))
    b.TRACKERS = ("data/30-day-sprint-tracker.json",)
    assert b.refresh(tools) is False
    saved = json.load(open("sponsor_page_stats.json"))
    assert saved["visits"]["avg7"] == 565 and saved["visits"]["visits_30d"] == 11290, saved
    assert saved["followers"]["clampdown19"] == 2192 and saved["followers"]["agentscouthq"] == 22, saved
    assert not os.path.exists("submit.html")
    home = ('<header class="hero"><div class="wrap"><span class="eyebrow">x</span><h1>AgentScout</h1>'
            '<p class="lede">y</p><!--hero-stats--><aside class="hero-stats">old</aside><!--/hero-stats-->'
            '<form class="spanel"></form></div></header>')
    open("index.html", "w").write(home)
    assert b.refresh_home()
    card = open("index.html").read()
    assert "~565" in card and "11,290" in card and "2,214" in card, card
    assert "Updated daily \u00b7 as of Dec 27, 2026" in card, card
    assert "~528" not in card and "2,217" not in card
    print("test_sponsor_stats OK")

run()
