"""TASK-65/66 sponsor rails: config, CSS, JS renderer and submit.html section agree."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

import build_sponsor_rail

cfg = build_sponsor_rail.load()
assert [s["id"] for s in cfg["slots"]] == ["T1", "T2", "T3", "B1", "B2", "B3"]
taken = {s["id"]: s["name"] for s in cfg["slots"] if s["name"]}
# Owner correction (Dec 24, 2026): TestMu Embody and StaticBox were mock-up placeholders only.
# All six rail slots are open until a sponsor buys one.
assert taken == {}, taken
assert all(not s["url"] and not s["logo"] for s in cfg["slots"])

css = open("styles.css").read()
# sponsor.html is now a noindex redirect to submit.html. Rail CSS lives in styles.css.
_sp = open("sponsor.html").read()
assert "sp-tape-pulse" not in css
# TASK-67: 46px top-rail space reserved from first paint (no refresh jump),
# cleared atomically by .has-sp-tape.
for needle in ("body{padding-top:46px;padding-bottom:46px}",
               'body:not(.has-sp-tape)::before{content:"";position:absolute;top:0;left:0;right:0;box-sizing:border-box;height:46px;background:#0E1015;border-bottom:1px solid #2A2F3A;pointer-events:none;z-index:55}',
               "html[data-theme=light] body:not(.has-sp-tape)::before{background:#F4F5F7;border-bottom-color:#D8DCE3}",
               "body.has-sp-tape{padding-top:0}",
               "@media(scripting:none){body{padding-top:0;padding-bottom:0}body:not(.has-sp-tape)::before{content:none}}",
               "@media print{.sp-tape{display:none!important}body{padding-top:0;padding-bottom:0}body:not(.has-sp-tape)::before{content:none}"):
    assert needle in css, needle
for needle in [
    ".sp-tape{height:46px",
    ".sp-tape.top{position:sticky;top:0;z-index:55;border-bottom:1px solid #2A2F3A}",
    ".sp-tape.bottom{position:fixed;left:0;right:0;bottom:0;z-index:60;border-top:1px solid #2A2F3A}",
    "body.has-sp-tape nav.sitenav{top:46px}",
    "body.has-sp-tape{padding-bottom:46px}",
    "animation:sp-tape-scroll 70s linear infinite",
    ".sp-tape-item:not(.open) .sp-tape-label{max-width:160px",
    "@media(max-width:420px){.sp-tape-item:not(.open) .sp-tape-label{max-width:130px}}",
    "@keyframes sp-tape-shimmer",
    ".sp-tape-item.open .sp-tape-label{color:#5EEAD4",
    "drop-shadow(0 0 8px rgba(45,212,191,.55))",
    "html[data-theme=light] .sp-tape-item.open .sp-tape-label{color:#0F766E",
    "-webkit-text-fill-color:#5EEAD4",
    "html[data-theme=light] .sp-tape-item.open .sp-tape-label{-webkit-text-fill-color:#0F766E",
    "background-clip:text",
    "prefers-reduced-motion:reduce",
    "html[data-theme=light] .sp-tape",
]:
    assert needle in css, needle

js = open("app.js").read()
for needle in ["sp-tape ", "data/sponsor_rail.json", "submit.html#rail-slots", "sponsored nofollow"]:
    assert needle in js, needle
# Embedded fallback must mirror the config file.
for s in cfg["slots"]:
    if s["name"]:
        assert s["url"] in js and s["logo"] in js, s["id"]

page = open("submit.html").read()
sponsor_page = open("sponsor.html").read()
for needle in ['id="rail-slots"', "Sponsor Rail Slots — $39/month",
               "background:var(--card)", ".rail-slots{", "#rail-slots{scroll-margin-top:62px;margin-top:36px}",
               'id="tier-free"', 'id="tier-fast-track"', 'id="tier-category-pin"',
               'id="tier-sponsor"', 'id="sponsor-rail"',
               "#tier-free,#tier-fast-track,#tier-category-pin,#tier-sponsor,#sponsor-rail,#rail-slots{scroll-margin-top:120px}"]:
    assert needle in page, needle
assert "30-day review" in page
assert "10-day review" not in page
assert "4-Tier" not in page
assert "5-Tier Launch & Placement Visibility Map" in page
# sponsor.html is a clean redirect to submit.html.
for needle in [
    '<meta http-equiv="refresh" content="0;url=submit.html">',
    '<link rel="canonical" href="https://agentscouthq.com/submit.html">',
    '<meta name="robots" content="noindex,follow">',
    'location.replace("submit.html" + (location.hash || ""))',
    'Continue to AgentScout Pricing &amp; Submissions',
]:
    assert needle in sponsor_page, needle
assert 'id="rail-slots"' not in sponsor_page and 'id="sponsor-ad-policy"' not in sponsor_page
for gone in ("$149", "$349", "$499", "Sponsored Guide Mention", "Monthly Sitewide Sponsor", "Launch Month Bundle"):
    assert gone not in sponsor_page, gone
assert page.count("Take this slot") == 6
assert "rail-slot taken" not in page and ">Taken<" not in page
# Live $39/month per-slot Stripe Payment Links (Dec 27, 2026, TASK-79).
LIVE = {
    "T1": "https://buy.stripe.com/3cI28sdhp7ptcxfcLNe7m0v",
    "T2": "https://buy.stripe.com/7sY28s1yHbFJdBjbHJe7m0w",
    "T3": "https://buy.stripe.com/8x200k2CLdNR7cVeTVe7m0x",
    "B1": "https://buy.stripe.com/5kQ6oI9194dh0OxeTVe7m0y",
    "B2": "https://buy.stripe.com/5kQ14oelt4dh1SB5jle7m0z",
    "B3": "https://buy.stripe.com/6oU7sMcdl5hl9l3eTVe7m0A",
}
assert {s["id"]: s.get("checkout_url") for s in cfg["slots"]} == LIVE
assert len(set(LIVE.values())) == 6
for sid, url in LIVE.items():
    assert url in page, sid  # every slot's exact live link is on submit.html
import re
buttons = {}
checkout_hrefs = {}
checkout_urls = {}
for art in re.findall(r'<article class="rail-slot open".*?</article>', page, flags=re.S):
    sid = re.search(r'rail-slot-id">(\w\d) · ', art).group(1)
    buttons[sid] = re.search(r'href="([^"]+)"[^>]*>Take this slot', art).group(1)
    checkout_hrefs[sid] = re.search(r'data-checkout-href="([^"]+)"', art).group(1)
    checkout_urls[sid] = re.search(r'data-checkout-url="([^"]+)"', art).group(1)
    assert f'data-rail-slot="{sid}"' in art, sid
assert set(buttons) == {"T1", "T2", "T3", "B1", "B2", "B3"}, buttons
for sid, href in buttons.items():
    # Open slots send the buyer to the shared submit form, not straight to Stripe.
    assert href == "#free-form", (sid, href)
    assert checkout_urls[sid] == LIVE[sid], (sid, checkout_urls[sid])
    assert checkout_hrefs[sid] == LIVE[sid] + "?client_reference_id=rail-" + sid.lower(), (sid, checkout_hrefs[sid])
# Form wiring: rail_39 reuses the existing tool fields and only asks for rail extras.
for needle in [
    'value="rail_39"',
    "$39/month Sponsor Rail + Fast-Track (recurring · cancel anytime)",
    'id="rail-details"',
    'name="rail_slot"',
    'name="rail_logo_url"',
    'name="rail_label"',
    'placeholder="https://... (optional — defaults to your site\'s favicon)"',
    'placeholder="Optional 2–3 word label (defaults to your category)"',
    'maxlength="32"',
    'Submit Tool & Checkout ($39/mo via Stripe) →',
    "pickRailSlot",
    "railCheckoutUrl",
    "rail_slot:railSlot",
    'value="free"',
    'value="fast_29"',
    'value="featured_49"',
    'value="sponsor_99"',
]:
    assert needle in page, needle
assert page.count('<input type="radio" name="pkg"') == 5
for sid in ("T1", "T2", "T3", "B1", "B2", "B3"):
    assert f'<option value="{sid}">' in page, sid
assert "mailto:support@agentscouthq.com?subject=Sponsor%20Rail%20Slot%20" not in page
assert "until the checkout link is live" not in page
# No placeholder checkout URLs anywhere in the rail config, page, or renderer.
for f in ("data/sponsor_rail.json", "sponsor.html", "submit.html", "build_sponsor_rail.py", "app.js"):
    txt = open(f).read().lower()
    for bad in ("buy.stripe.com/placeholder", "buy.stripe.com/test", "checkout_url_here", "stripe_placeholder"):
        assert bad not in txt, (f, bad)
# Per-slot checkout_url wins; a slot without one falls back to top-level stripe_checkout_url; mailto only if neither.
probe = json.loads(json.dumps(cfg))
t2 = next(s for s in probe["slots"] if s["id"] == "T2")
assert build_sponsor_rail.checkout_for(probe, t2) == LIVE["T2"]
t2.pop("checkout_url")
probe["stripe_checkout_url"] = "https://buy.stripe.com/fallbackExample"
assert build_sponsor_rail.checkout_for(probe, t2) == "https://buy.stripe.com/fallbackExample"
t3_card = build_sponsor_rail.slot_card(probe, next(s for s in probe["slots"] if s["id"] == "T3"))
assert LIVE["T3"] in t3_card
assert 'href="#free-form"' in t3_card and 'data-rail-slot="T3"' in t3_card
assert LIVE["T3"] + "?client_reference_id=rail-t3" in t3_card
t2_card = build_sponsor_rail.slot_card(probe, t2)
assert "fallbackExample" in t2_card
assert 'href="#free-form"' in t2_card and 'data-rail-slot="T2"' in t2_card
probe["stripe_checkout_url"] = ""
assert "mailto:support@agentscouthq.com?subject=Sponsor%20Rail%20Slot%20T2" in build_sponsor_rail.slot_card(probe, t2)
# app.js ignores checkout_url when deciding whether to re-render the rails.
assert "railView(cfg.slots)" in js
# TASK-67 FOUC guards: inline layout only in app.js, reduced-motion duplicate half stays hidden.
for needle in ['matchMedia("(prefers-reduced-motion: reduce)")',
               'tape.style.boxSizing="border-box";tape.style.height="46px"',
               'tape.style.overflowX="auto";tape.style.overflowY="hidden"',
               'track.style.display="flex";track.style.width="max-content";track.style.whiteSpace="nowrap"',
               'half.style.display=(h===1&&rm)?"none":"flex"',
               'a.style.display="flex";a.style.alignItems="center";a.style.height="46px";a.style.whiteSpace="nowrap"']:
    assert needle in js, needle
assert 'classList.remove("has-sp-tape")' not in js
# Slot cards stay on submit.html; the 3-step copy and full policy moved off this page.
rail_slice = page[page.index("<!--rail-slots:start-->"):page.index("<!--rail-slots:end-->")]
for gone in ["How it works — live in 3 steps:", "Sponsor Rail — Sitewide Placement ($39/mo + Fast-Track)",
             "Pick a slot &amp; check out", "Send your assets", "Quick policy check &amp; go live",
             'id="sponsor-ad-policy"', "AgentScout Sponsor Rail Ad Policy"]:
    assert gone not in rail_slice, gone
assert 'href="ad-policy.html"' in rail_slice
assert "Sponsor Rail Ad Policy &amp; Billing Terms" in rail_slice
assert 'style="color:var(--accent);text-decoration:underline;text-underline-offset:2px;font-weight:600"' in rail_slice
assert "Slots are clearly labeled as sponsored." in rail_slice
assert "background:var(--card)" in page and "color:var(--text)" in page
assert ".rail-slot{background:#171A22" not in page and "color:#E8EAF0" not in rail_slice
assert "Draft for" not in page and "Owner Review Notes" not in page
refunds = open("refunds.html").read()
assert refunds.count("$39/month recurring Sponsor Rail Slots") == 2
assert "After it starts, the refund is prorated for the time left" in refunds
assert refunds.count('href="ad-policy.html"') == 2
assert "submit.html#sponsor-ad-policy" not in refunds
assert "sponsor.html#sponsor-ad-policy" not in refunds
policy = open("ad-policy.html").read()
for needle in ['<title>Sponsor Rail Ad Policy · AgentScout</title>',
               'rel="canonical" href="https://agentscouthq.com/ad-policy.html"',
               'data-pagefind-weight="10"',
               "AgentScout Sponsor Rail Ad Policy",
               "1. What Sponsors Can &amp; Can't Say",
               "2. Prohibited Content",
               "3. Billing, Cancellation &amp; Refund Terms ($39/Month Recurring Slots)",
               "No partial-month or prorated refunds",
               "$39/month",
               'href="refunds.html"',
               "The AgentScout Team",
               "mailto:support@agentscouthq.com",
               "never affect organic directory rankings or review scores",
               "EU and UK buyers",
               "Sponsor Rail Ad Policy on this page"]:
    assert needle in policy, needle
assert "How it works — live in 3 steps:" not in policy
assert 'id="sponsor-ad-policy"' in policy
sitemap = open("sitemap-other.xml").read() + open("sitemap.xml").read()
assert "https://agentscouthq.com/ad-policy.html" in sitemap
assert "https://agentscouthq.com/privacy.html" in sitemap
assert "https://agentscouthq.com/refunds.html" in sitemap
# No mock-up placeholder sponsors anywhere in the rails.
for f, txt in (("app.js", js), ("sponsor.html", sponsor_page), ("submit.html", page), ("data/sponsor_rail.json", open("data/sponsor_rail.json").read())):
    for bad in ("TestMu", "StaticBox", "testmu-embody", "assets/logos/staticbox"):
        assert bad not in txt, (f, bad)
fb = js[js.index("var FALLBACK="):js.index("];", js.index("var FALLBACK="))]
assert fb.count('name:""') == 6, fb
# Existing submit elements preserved. The redirect keeps the active checkout URLs for the audit.
for needle in ["buy.stripe.com/3cIaEY6T15hlfJr135e7m0e", "buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00", "buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01"]:
    assert needle in sponsor_page, needle
for needle in ["buy.stripe.com", 'id="free-form"', 'id="sf"']:
    assert needle in page, needle

# TASK-79: $39/month + Fast-Track everywhere, no stale $150/Emerald copy.
assert cfg["price_usd"] == 39
assert all(s.get("category") == "" for s in cfg["slots"])
for needle in ["MONTHLY + FAST-TRACK", "Recurring · cancel anytime",
               "Sitewide rail on 7,600+ pages", "Same-day review + 7-day pin",
               "FAQPage schema &amp; pros/cons", "Dual X account post: founder &amp; AgentScout",
               "Same-day indexing", "7-day launch report",
               "Includes the full Fast-Track launch package, then renews at $39/month",
               "Already listed on AgentScout? We apply the Fast-Track boost to your existing listing",
               "category label"]:
    assert needle in page, needle
assert rail_slice.count("MONTHLY + FAST-TRACK") == 6
assert "price_usd:39" in js and 'category:""' in js and "s.category" in js
assert '"/month + FAST-TRACK"' in js
for f, txt in (("submit.html", page), ("sponsor.html", sponsor_page), ("refunds.html", refunds),
               ("app.js", js), ("build_sponsor_rail.py", open("build_sponsor_rail.py").read())):
    assert "$150" not in txt and "Emerald" not in txt, f

# Stale rail CSS cleanup stays linear and drops leftover form-detail rules.
stale = (
    "keep-before\n"
    "    #rail-details{old}\n"
    "    #rail-details[hidden]{display:none}\n"
    "    #rail-slots{scroll-margin-top:62px}\n"
    "    .rail-policy code,.rail-signup code{font-size:.92em}\n"
    "    #free-form,#rail-details,.spkg-opt-rail{scroll-margin-top:72px}\n"
    "    #rail-details h3{old}\n"
    "keep-after\n"
)
assert build_sponsor_rail.strip_stale_rail_css(stale) == "keep-before\nkeep-after\n"
assert "strip_stale_rail_css" in open("build_sponsor_rail.py").read()
assert "#rail-details\\[hidden\\]" not in open("build_sponsor_rail.py").read()

# Footer Company column gets Ad Policy from app.js, matching the Creator Toolkit injector.
assert "footerAdPolicy" in js
assert 'a[href$="ad-policy.html"]' in js
assert 'refunds.after(a)' in js
assert 'ad-policy.html">Ad Policy</a>' in open("data/detail.tpl").read()
for rel in ("index.html", "submit.html", "privacy.html", "refunds.html", "about.html", "ad-policy.html"):
    html = open(rel).read()
    assert 'app.js?v=' in html, rel
    assert '<h2>Company</h2>' in html, rel
    assert 'refunds.html">Refunds</a>' in html, rel

# 5-tier comparison, Pricing menu cleanup, and custom sponsorship note.
index = open("index.html").read()
assert "$39/month Sponsor Rail + Fast-Track" in index
assert 'href="submit.html#rail-slots"' in index
assert "Compare all 5 packages ($0 / $15 / $39/mo / $49 / $99)" in index
assert "Compare all 4 packages" not in index
assert "$39/month Sponsor Rail + Fast-Track" in page
assert 'href="submit.html#rail-slots"' in page
assert "Choosing a paid boost ($15 Fast-Track, $39/mo Sponsor Rail, $49 Category Pin, or $99 1-Week Sponsor)" in page
assert "Need a custom sponsorship or multi-month placement? Email" in page
assert 'class="mcta-acts"><a class="btn primary" href="submit.html">Pricing</a></div>' in index
assert 'class="mcta-acts"><a class="btn primary" href="submit.html">Pricing</a></div>' in page
assert 'class="hide" href="submit.html">Submit a tool</a>' in index
assert 'class="hide" href="submit.html">Submit a tool</a>' in page
assert ">Submit a tool<" in index and ">Submit a tool<" in page
assert "menuPricing" in js and "footerPricing" in js
assert 'href="../submit.html">Pricing</a>' in open("data/detail.tpl").read()
assert 'class="hide" href="../submit.html">Submit a tool</a>' in open("data/detail.tpl").read()
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import morning_audit
from pathlib import Path
assert morning_audit.submit_link_problems(Path(".")) == []
assert morning_audit.frozen_nav_problems(Path(".")) == []

# Section regeneration is idempotent. The dedicated policy page is rewritten by build_tasks.
before = open("submit.html").read()
build_sponsor_rail.refresh()
assert open("submit.html").read() == before
before_redirect = open("sponsor.html").read()
import build_sponsor
build_sponsor.write_redirect()
assert open("sponsor.html").read() == before_redirect
assert build_sponsor.is_redirect_page(before_redirect)
os.environ["NO_PAGEFIND"] = "1"
import build_tasks
before_policy = open("ad-policy.html").read()
build_tasks.ad_policy_page()
assert open("ad-policy.html").read() == before_policy
build_tasks.ad_policy_page()
assert open("ad-policy.html").read() == before_policy

print("test_sponsor_rail: ok")
