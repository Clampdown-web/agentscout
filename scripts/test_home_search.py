#!/usr/bin/env python3
"""Homepage search stays visible above the Directory results."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
home = (ROOT / "index.html").read_text(encoding="utf-8")
css = (ROOT / "home-v2.css").read_text(encoding="utf-8")

assert 'id="spanel"' in home
assert home.count('id="spanel"') == 1
assert 'id="q"' in home and 'id="fcat"' in home and 'id="fprice"' in home
assert 'id="sort"' in home and 'id="fos"' in home and 'id="freset"' in home
assert home.find('id="new-today"') < home.find('id="spanel"') < home.find('id="directory"')
assert "clip:rect(0 0 0 0)" not in css.split("#spanel")[1][:240] if "#spanel" in css else True
assert "Results for the search and filters above." in home
assert "at the top of the page" not in home
assert 'id="editsearch"' in home and 'href="#spanel"' in home
assert 'id="ask-agentscout"' in home
assert 'id="recent"' not in home
assert "RECENT-START" not in home
assert 'id="new-today"' in home
assert "Or browse all tools →" in home
js = (ROOT / "home-v2.js").read_text(encoding="utf-8")
assert "See all " in js and "matches →" in js
assert "data-see-all" in js
assert "slice(0,4)" in js
print("test_home_search: ok")
