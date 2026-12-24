"""TASK-65 sponsor rails: config, CSS, JS renderer and sponsor.html section agree."""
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
assert taken == {"T1": "TestMu Embody", "B1": "StaticBox"}, taken

css = open("styles.css").read()
for needle in [
    ".sp-tape{height:46px",
    ".sp-tape.top{position:sticky;top:0;z-index:55;border-bottom:1px solid #2A2F3A}",
    ".sp-tape.bottom{position:fixed;left:0;right:0;bottom:0;z-index:60;border-top:1px solid #2A2F3A}",
    "body.has-sp-tape nav.sitenav{top:46px}",
    "body.has-sp-tape{padding-bottom:46px}",
    "animation:sp-tape-scroll 70s linear infinite",
    ".sp-tape-item:not(.open) .sp-tape-label{max-width:160px",
    "@media(max-width:420px){.sp-tape-item:not(.open) .sp-tape-label{max-width:130px}}",
    "animation:sp-tape-pulse",
    "prefers-reduced-motion:reduce",
    "html[data-theme=light] .sp-tape",
]:
    assert needle in css, needle

js = open("app.js").read()
for needle in ["sp-tape ", "data/sponsor_rail.json", "sponsor.html#rail-slots",
               "TestMu Embody", "StaticBox", "sponsored nofollow"]:
    assert needle in js, needle
# Embedded fallback must mirror the config file.
for s in cfg["slots"]:
    if s["name"]:
        assert s["url"] in js and s["logo"] in js, s["id"]

page = open("sponsor.html").read()
for needle in ['id="rail-slots"', "Sponsor Rail Slots — $150/month",
               "TestMu Embody", "StaticBox", "Taken",
               "background:#171A22", "background:#0E1015",
               ".sp-tape{height:46px"]:
    assert needle in page, needle
assert page.count("Take this slot") == 4
assert page.count("mailto:support@agentscouthq.com?subject=Sponsor%20Rail%20Slot%20") == 4
# Existing sponsor elements preserved.
for needle in ["buy.stripe.com", "application/ld+json", 'data-stat="visits"']:
    assert needle in page, needle

# Section regeneration is idempotent.
before = open("sponsor.html").read()
build_sponsor_rail.refresh()
assert open("sponsor.html").read() == before

print("test_sponsor_rail: ok")
