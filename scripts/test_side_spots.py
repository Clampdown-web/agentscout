"""Side Spots mirror the sponsor rail checks: config, submit section, form select, homepage cards."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

import build_side_spots

cfg = build_side_spots.load()
assert [s["id"] for s in cfg["slots"]] == ["S1", "S2"]
assert cfg["price_usd"] == 59 and cfg["billing"] == "month"
assert all(not s["name"] and not s["url"] and not s["logo"] for s in cfg["slots"])

LIVE = {
    "S1": "https://buy.stripe.com/5kQ4gAa5d5hlcxf9zBe7m0E",
    "S2": "https://buy.stripe.com/bJe9AUgtBh03gNvdPRe7m0F",
}
assert {s["id"]: s.get("checkout_url") for s in cfg["slots"]} == LIVE
assert len(set(LIVE.values())) == 2

page = open("submit.html", encoding="utf-8").read()
for needle in [
    'id="tier-sidespot"',
    "Two homepage spots, S1 and S2",
    "same-day review plus a 7-day Launch Boost",
    "Cancel anytime",
    "Our rankings are never paid, and sponsored spots are always labeled.",
    "Your logo, name, one-line pitch, and a Visit link to your site",
    "pinned while the feed scrolls",
    'Side Spot + Fast-Track <span class="hl">— $59/month</span>',
    'id="side_slot"',
    'name="side_slot"',
    'value="sidespot_59"',
    "pickSideSlot",
    "sideCheckoutUrl",
    LIVE["S1"],
    LIVE["S2"],
]:
    assert needle in page, needle
assert "join waitlist" not in page
assert "STRIPE_S2_LINK_PENDING" not in page
assert "STRIPE_SIDESPOT_LINK_PENDING" not in page
avg, visits_30, combined = build_side_spots.audience_figures()
assert f"about {avg:,} visits a day" in page
assert f"{visits_30:,} visits in the last 30 days" in page
assert f"{combined:,} combined X followers" in page
assert "Sitewide rail on" not in page.split('id="tier-sidespot"', 1)[1].split("<!--side-spots:end-->", 1)[0]

buttons = {}
for art in re.findall(r'<article class="side-slot open".*?</article>', page, flags=re.S):
    sid = re.search(r'side-slot-id">(\w\d) · ', art).group(1)
    buttons[sid] = re.search(r'href="([^"]+)"[^>]*>Buy<', art).group(1)
    assert f'data-side-slot="{sid}"' in art, sid
    assert re.search(r'data-checkout-url="([^"]+)"', art).group(1) == LIVE[sid]
    assert re.search(r'data-checkout-href="([^"]+)"', art).group(1) == LIVE[sid] + "?client_reference_id=side-" + sid.lower()
assert set(buttons) == {"S1", "S2"}, buttons
assert all(href == "#free-form" for href in buttons.values())
assert page.count('<article class="side-slot open"') == 2
assert "side-slot taken" not in page

for sid in ("S1", "S2"):
    assert f'<option value="{sid}">' in page, sid

# Taken slots stay visible and disabled, and the card shows Taken instead of Buy.
probe = json.loads(json.dumps(cfg))
probe["slots"][0]["name"] = "Example Spot"
probe["slots"][0]["url"] = "https://example.com"
probe["slots"][0]["logo"] = "logo-wordmark.svg"
taken_card = build_side_spots.slot_card(probe, probe["slots"][0])
assert "Taken" in taken_card and ">Buy<" not in taken_card
opts = build_side_spots.slot_options_html(probe)
assert '<option value="S1" disabled>S1 (taken)</option>' in opts
assert '<option value="S2">S2</option>' in opts

home = open("index.html", encoding="utf-8").read()
assert "Advertise here · $59/mo" not in home
assert 'class="sidecard' not in home
# Unsold Side Spot cards stay off the homepage. The comparison table, visible FAQ,
# and FAQ JSON-LD still name the $59 package.
assert home.count("$59/month Homepage Side Spot + Fast-Track (2 spots)") >= 3
assert home.count('href="submit.html#tier-sidespot"') >= 2
assert "Compare all 6 packages ($0 / $15 / $39/mo / $49 / $59/mo / $99)" in home
assert "Optional paid boosts" in home
assert home.count("submit.html#tier-sidespot") == home.count('href="submit.html#tier-sidespot"')
assert "Advertise here" not in home
assert 'id="feedside"' in home
assert "Most loved" in home or "Most <span class=\"hl\">loved</span>" in home
js = open("home-v2.js", encoding="utf-8").read()
assert "data/side_spots.json" in js
assert "Advertise here" not in js
assert 'return "";' in js

import build_home_v2
assert build_home_v2.side_html("S1") == ""
assert build_home_v2.side_html("S2", phone=True) == ""
_orig_slots = build_home_v2.side_slots
build_home_v2.side_slots = lambda: {
    "S1": {"name": "Example Spot", "url": "https://example.com", "logo": "", "description": "A booked side spot"},
    "S2": {"name": "", "url": "", "logo": "", "description": ""},
}
taken_home = build_home_v2.side_html("S1")
assert "Example Spot" in taken_home and 'class="sidecard"' in taken_home
assert "Advertise here" not in taken_home
assert build_home_v2.side_html("S2") == ""
build_home_v2.side_slots = _orig_slots

submit = open("submit.html", encoding="utf-8").read()
assert 'id="tier-sidespot"' in submit
assert ">Buy<" in submit
assert 'data-placement-preview="sidespot_59"' in submit

for path in ("data/side_spots.json", "submit.html", "build_side_spots.py", "api/products.json", ".well-known/acp.json"):
    text = open(path, encoding="utf-8").read()
    assert "STRIPE_S2_LINK_PENDING" not in text
    assert "STRIPE_SIDESPOT_LINK_PENDING" not in text
    assert LIVE["S1"] in text or path.endswith("side_spots.json") or path.endswith("submit.html") or path.endswith(".py")
assert LIVE["S1"] in open("api/products.json", encoding="utf-8").read()
assert LIVE["S2"] in open("api/products.json", encoding="utf-8").read()
assert LIVE["S2"] in open(".well-known/acp.json", encoding="utf-8").read()

print("test_side_spots: ok")
