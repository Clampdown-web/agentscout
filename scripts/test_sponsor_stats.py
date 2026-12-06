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
    """The hand-written page keeps one FAQ answer in the visible copy and the JSON-LD, with no subscriber sentence."""
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    s = open(os.path.join(root, "sponsor.html"), encoding="utf-8").read()
    assert "subscriber" not in s.lower()
    assert s.count(FAQ) == 2, s[s.find("How much traffic"):s.find("How much traffic") + 800]
    return s

def run():
    real = _real_page()
    d = tempfile.mkdtemp(); os.chdir(d); os.makedirs("data", exist_ok=True)
    open("sponsor.html", "w").write(PAGE)
    json.dump(STATE, open("sponsor_page_stats.json", "w"))
    open("sitemap.xml", "w").write("<urlset>" + "".join(f"<url><loc>https://x/tools/t{i}.html</loc></url>" for i in range(4)) + "<url><loc>https://x/</loc></url></urlset>")
    json.dump({"catalog": {"live": 3, "mcp_last_checked": "2026-12-02 04:00"}}, open("status.json", "w"))
    tools = [{"category": "MCP servers"}, {"category": "MCP servers"}, {"category": "x"}, {"category": "x"}]
    b.FEED = os.path.join(d, "feed.json"); b.TRACKERS = ()
    b.PAGE = "sponsor.html"
    # 1. no feed and no tracker: visits and followers keep their old values and dates
    assert b.refresh(tools); s = open("sponsor.html").read()
    assert "About 400" in s and "average about 400, as of Dec 1, 2026" in s, s
    assert "@clampdown19 10 and @AgentScoutHQ 2, as of Dec 1, 2026, 9:00 AM PT" in s
    assert "<b>2</b><span>MCP servers tracked; 3 were live on Dec 2, 2026.</span>" in s
    assert "<b>4</b><span>tools in the directory (4 tool pages in the sitemap).</span>" in s
    assert "<b>5</b><span>pages in the sitemap.</span>" in s
    assert "NaN" not in s and "None" not in s and "subscriber" not in s
    assert s.count(FAQ) == 2, "FAQ visit numbers must survive the box refresh"
    # 2. a fresh feed updates visits (round down headline)
    json.dump({"visits_7d_total": 2286, "days": 7, "as_of": "2026-12-04"}, open(b.FEED, "w"))
    b.refresh(tools); s = open("sponsor.html").read()
    assert "About 300" in s and "average about 327, as of Dec 4, 2026" in s and 'data-stat="asof">Dec 4, 2026<' in s
    assert s.count(FAQ) == 2 and "about 318" in s, "rewriting the visits box must leave the FAQ visit numbers"
    # 3. idempotent
    before = open("sponsor.html").read(), open("sponsor_page_stats.json").read()
    assert b.refresh(tools) is False
    assert before == (open("sponsor.html").read(), open("sponsor_page_stats.json").read())
    # 4. an older feed never overwrites a newer value; a bad feed is ignored
    json.dump({"visits_7d_total": 1, "as_of": "2026-11-01"}, open(b.FEED, "w")); b.refresh(tools)
    json.dump({"visits_7d_total": "x", "as_of": "bad"}, open(b.FEED, "w")); b.refresh(tools)
    assert "average about 327" in open("sponsor.html").read()
    # 5. nothing outside the marked boxes changed
    s = open("sponsor.html").read()
    for keep in ('<p>Keep me. $99 <a href="https://buy.stripe.com/x">Pay</a></p>', "Keep this wording.</p>", FAQ, "<p>Tail</p>"):
        assert keep in s
    assert real.count(FAQ) == 2
    # 6. a page without markers is left alone
    open("sponsor.html", "w").write("<html>old page</html>"); assert b.refresh(tools) is False
    print("test_sponsor_stats OK")

run()
