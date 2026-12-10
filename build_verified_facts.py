"""Verified-facts block on tool pages.

A short list near the top of a tool page, built only from data the repo
already stores. A missing fact is left out. Nothing is guessed.

The pilot allowlist is data/verified_facts_allowlist.json. "mode": "pilot"
stamps only "slugs". "mode": "all" stamps every published tool page that is
not on the takedown list and is not a redirect or noindex stub. Run:

    python3 build_verified_facts.py

That rewrites the pages in scope. It does not run build_site.py.

The block is its own marker (<!--vf:facts-->) and this file owns it.
List-page answer copy lives in build_list_copy.py and build_aeo.py.

dateModified, the visible Updated line, and sitemap lastmod move only when
the block's wording changes. A later link-check date inside the block is a
stamp, the same way the rest of the site treats "Link checked", and does not
move the page date. data/verified_facts_dates.json records the day the
wording last changed. build_lastmod reads that file so a later full build
does not put the old listing date back.
"""
import datetime
import html
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

ALLOW = "data/verified_facts_allowlist.json"
DATES = "data/verified_facts_dates.json"
SITE = "https://agentscouthq.com"
BANNED = ("fully automated", "hand-tested", "personally reviewed")
PRICE_EMPTY = {"", "see site", "unknown", "n/a", "not listed", "none"}
PRICE_MAX = 160
_MARK = re.compile(r"<!--vf:facts-->.*?<!--/vf:facts-->", re.S)
_DATE = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}\b"
    r"|\b\d{4}-\d{2}-\d{2}\b"
)
e = lambda s: html.escape(str(s or ""), quote=True)


def pacific_today():
    return datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()


def _day(value):
    s = str(value or "")[:10]
    return s if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else ""


def _pretty(day):
    return datetime.date.fromisoformat(day).strftime("%B %-d, %Y")


def load_config(path=ALLOW):
    doc = json.load(open(path, encoding="utf-8"))
    mode = str(doc.get("mode") or "pilot").strip().lower()
    if mode not in ("pilot", "all"):
        raise SystemExit(f"verified facts mode must be pilot or all, not {mode!r}")
    slugs = []
    for slug in doc.get("slugs") or []:
        if isinstance(slug, str) and slug and slug not in slugs:
            slugs.append(slug)
    return mode, slugs


def _substance(block):
    return _DATE.sub("", block or "")


def plan_update(old_block, new_block):
    """same: nothing to write. dates: refresh the stamp, keep the page date. substance: the wording changed."""
    if old_block == new_block:
        return "same"
    if _substance(old_block) == _substance(new_block):
        return "dates"
    return "substance"


def link_sentence(tool, codes, checked):
    """Last link check we actually stored. No HTTP code is invented for a normal listing."""
    dead = str(tool.get("link_status") or "").strip().lower() == "dead"
    if dead:
        day = _day(tool.get("checked")) or _day(tool.get("verified"))
        if not day:
            return None
        return f"Link check: the official link was not reachable on {_pretty(day)}."
    if codes:
        import build_aicite
        label, _detail = build_aicite.lstat(codes)
        day = _day(checked) or _day(tool.get("verified"))
        if day and label == "OK":
            return f"Link check: the official link was up on {_pretty(day)}."
        if day and label == "Reachable, blocks automated checks":
            return f"Link check: the official link was reachable on {_pretty(day)}, and it blocked the automated check."
        if day and label in ("Error", "Not responding"):
            return f"Link check: the official link did not respond on {_pretty(day)}."
    day = _day(tool.get("verified"))
    if not day:
        return None
    return f"Link check: the official link was checked on {_pretty(day)}."


def handshake_sentence(probe):
    """Only an MCP server that answered. A miss, a login wall, or a missing count is left out."""
    if not isinstance(probe, dict) or probe.get("outcome") != "responded":
        return None
    day = _day(probe.get("ts"))
    when = f" on {_pretty(day)}" if day else ""
    count = probe.get("tool_count")
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        return f"MCP handshake: the server answered{when}."
    noun = "tool" if count == 1 else "tools"
    return f"MCP handshake: the server answered{when} and listed {count:,} {noun}."


def pricing_sentence(tool):
    """The pricing line already on the listing. A long price table stays off this short block."""
    detail = " ".join(str(tool.get("pricing_detail") or "").split())
    label = " ".join(str(tool.get("pricing") or "").split())
    if detail and detail.lower() not in PRICE_EMPTY and len(detail) <= PRICE_MAX:
        text = detail
    elif label and label.lower() not in PRICE_EMPTY:
        text = label
    else:
        return None
    if text[-1] not in ".!?":
        text += "."
    return f"Pricing, as the maker states it: {text}"


def rank_sentence(category, position, total):
    if not category or not position or not total:
        return None
    return f"Category rank: {position:,} of {total:,} on the {category} page."


def sentences_for(tool, codes, checked, probe, position):
    """Return (sentences, missing field names). Missing means that line was left out."""
    rank = rank_sentence(position[2], position[0], position[1]) if position else None
    fields = (
        ("link", link_sentence(tool, codes, checked)),
        ("handshake", handshake_sentence(probe)),
        ("pricing", pricing_sentence(tool)),
        ("rank", rank),
    )
    lines = []
    missing = []
    for name, line in fields:
        if line:
            lines.append(line)
        else:
            missing.append(name)
    return lines, missing


def facts_html(sentences):
    if not sentences:
        return ""
    text = " ".join(sentences)
    hit = [w for w in BANNED if w in text.lower()]
    if hit:
        raise SystemExit("banned wording in verified facts: " + ", ".join(hit))
    items = "".join(f"<li>{e(line)}</li>" for line in sentences)
    return (
        "<!--vf:facts-->"
        '<section class="vfacts" aria-label="Verified facts" '
        'style="margin:0 0 22px;padding:12px 14px;max-width:68ch;border:1px solid var(--line);'
        'border-radius:12px;background:var(--card);font-size:14.5px;line-height:1.55">'
        '<h2 style="font-size:15px;margin:0 0 8px">Verified facts</h2>'
        f'<ul style="margin:0;padding-left:18px">{items}</ul></section>'
        "<!--/vf:facts-->"
    )


def place_block(html, block):
    if _MARK.search(html):
        return _MARK.sub(lambda _m: block, html, count=1)
    if not block:
        return html
    updated = re.search(r'<p class="updated">.*?</p>', html, re.S)
    if updated:
        i = updated.end()
        return html[:i] + block + html[i:]
    lede = re.search(r'<p class="lede"[^>]*>.*?</p>', html, re.S)
    if not lede:
        return None
    i = lede.end()
    return html[:i] + block + html[i:]


def stamp_page_date(html, slug, day):
    pretty = _pretty(day)
    tag = f'<p class="updated">Updated <time datetime="{day}">{pretty}</time></p>'
    if re.search(r'<p class="updated">', html):
        html = re.sub(r'<p class="updated">.*?</p>', lambda _m: tag, html, count=1, flags=re.S)
    else:
        lede = re.search(r'<p class="lede"[^>]*>.*?</p>', html, re.S)
        if lede:
            html = html[:lede.end()] + tag + html[lede.end():]
    pat = re.compile(r'("@type": "WebPage"[^{]*?"dateModified": ")(\d{4}-\d{2}-\d{2})(")')
    html, n = pat.subn(lambda m: m.group(1) + day + m.group(3), html, count=1)
    if n != 1:
        raise SystemExit(f"tools/{slug}.html has no WebPage dateModified to update")
    return html


def _head_guard(before, after, slug):
    def bits(doc):
        title = re.search(r"<title>(.*?)</title>", doc, re.S)
        meta = re.search(r'<meta name="description" content="([^"]*)"', doc)
        robots = re.search(r'<meta name="robots" content="([^"]*)"', doc)
        canon = re.search(r'rel="canonical" href="([^"]+)"', doc)
        return (
            title.group(1) if title else "",
            meta.group(1) if meta else "",
            robots.group(1) if robots else "",
            canon.group(1) if canon else "",
        )
    if bits(before) != bits(after):
        raise SystemExit(f"tools/{slug}.html title, meta, robots, or canonical changed")


def _page_ok(path):
    head = open(path, encoding="utf-8", errors="ignore").read(1500)
    if 'http-equiv="refresh"' in head:
        return False
    if 'name="robots" content="noindex' in head:
        return False
    return True


def category_positions(tools):
    """1-based place on the category page, in that page's default order.

    New listings from the last week come first, then tools.json order.
    Media and art categories lead with agentic tools. Discontinued listings
    stay hidden on the category page until the checkbox, so they are not counted.
    """
    import build_extras as X
    groups = {}
    for tool in tools:
        groups.setdefault(tool.get("category") or "", []).append(tool)
    out = {}
    for category, items in groups.items():
        visible = [tool for tool in items if not X.is_disc(tool)]
        path = f"categories/{X.catslug(category)}.html" if category else ""
        ordered = X.agentic_first(path, X.newfirst(visible)) if category else visible
        total = len(ordered)
        for index, tool in enumerate(ordered, 1):
            out[tool["slug"]] = (index, total, category)
    return out


def _load_dates():
    if not os.path.exists(DATES):
        return {}
    try:
        doc = json.load(open(DATES, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(doc, dict):
        return {}
    return {k: v for k, v in doc.items() if isinstance(k, str) and _day(v)}


def _save_dates(dates):
    os.makedirs("data", exist_ok=True)
    json.dump(dict(sorted(dates.items())), open(DATES, "w", encoding="utf-8"), indent=1)
    open(DATES, "a", encoding="utf-8").write("\n")


def _bump_saved_date(slug, day):
    path = "data/lastmod.json"
    text = open(path, encoding="utf-8").read()
    pat = re.compile(rf'("{re.escape(slug)}": \[\n"[0-9a-f]+",\n")(\d{{4}}-\d{{2}}-\d{{2}})("\n\])')
    new, n = pat.subn(lambda m: m.group(1) + day + m.group(3), text, count=1)
    if n != 1:
        raise SystemExit(f"data/lastmod.json has no listing date for {slug}")
    if new != text:
        open(path, "w", encoding="utf-8").write(new)
    url = f"{SITE}/tools/{slug}.html"
    import build_extras as _X
    section = _X.sitemap_section_for_url(url) if _X.sitemap_is_index() else "sitemap.xml"
    wrote = False
    for name in (section, "sitemap-core.xml"):
        sm = open(name, encoding="utf-8").read()
        spat = re.compile(rf"(<loc>{re.escape(url)}</loc><lastmod>)([^<]*)(</lastmod>)")
        if not spat.search(sm):
            if name == section:
                raise SystemExit(f"{name} is missing {url}")
            continue
        sm2, _n = spat.subn(lambda m: m.group(1) + day + m.group(3), sm, count=1)
        if sm2 != sm:
            open(name, "w", encoding="utf-8").write(sm2)
            wrote = True
    if wrote and _X.sitemap_is_index():
        _X.split_sitemap_index()


def _targets(tools, mode, slugs):
    import sys
    sys.path.insert(0, "scripts")
    from takedown_blocklist import blocked_tool
    by = {tool["slug"]: tool for tool in tools if tool.get("slug")}
    chosen = [tool["slug"] for tool in tools if tool.get("slug")] if mode == "all" else list(slugs)
    if mode == "pilot" and len(chosen) != len(set(chosen)):
        raise SystemExit("verified facts allowlist repeats a slug")
    keep = []
    skipped = []
    for slug in chosen:
        tool = by.get(slug)
        if not tool:
            skipped.append((slug, "not in tools.json"))
            continue
        if blocked_tool(tool):
            skipped.append((slug, "takedown"))
            continue
        path = f"tools/{slug}.html"
        if not os.path.exists(path) or not _page_ok(path):
            skipped.append((slug, "missing, redirect, or noindex"))
            continue
        keep.append(slug)
    if mode == "pilot" and len(keep) > len(slugs):
        raise SystemExit("pilot mode tried to stamp more pages than the allowlist")
    return keep, skipped


def run(tools=None, today=None):
    if tools is None:
        tools = json.load(open("tools.json", encoding="utf-8"))
    if today is None:
        today = pacific_today()
    mode, slugs = load_config()
    targets, skipped = _targets(tools, mode, slugs)
    by = {tool["slug"]: tool for tool in tools if tool.get("slug")}
    positions = category_positions(tools)
    import build_extras
    probes = build_extras.latest_mcp_probes(".")
    try:
        link = json.load(open("data/mcp_link_status.json", encoding="utf-8"))
    except (OSError, ValueError):
        link = {}
    codes_all = link.get("results") or {}
    checked = str(link.get("checked") or "")
    dates = _load_dates()
    changed = []
    refreshed = []
    missing = {name: [] for name in ("link", "handshake", "pricing", "rank")}
    rendered = {}
    scope = set(targets)
    # Pages that used to carry the block and left the allowlist lose it.
    extra = [slug for slug in dates if slug not in scope and os.path.exists(f"tools/{slug}.html")]
    for slug in targets + extra:
        path = f"tools/{slug}.html"
        tool = by.get(slug)
        html = open(path, encoding="utf-8").read()
        old = _MARK.search(html)
        old_block = old.group(0) if old else ""
        if slug not in scope or not tool:
            new_block = ""
            miss = []
        else:
            codes = codes_all.get(slug) if tool.get("category") == "MCP servers" else None
            lines, miss = sentences_for(tool, codes, checked, probes.get(slug), positions.get(slug))
            for name in miss:
                missing[name].append(slug)
            new_block = facts_html(lines)
            rendered[slug] = lines
        kind = plan_update(old_block, new_block)
        if kind == "same":
            continue
        updated = place_block(html, new_block)
        if updated is None:
            skipped.append((slug, "no lede"))
            continue
        if kind == "substance":
            updated = stamp_page_date(updated, slug, today)
        _head_guard(html, updated, slug)
        if 'name="robots" content="noindex' in updated and 'name="robots" content="noindex' not in html:
            raise SystemExit(f"tools/{slug}.html gained noindex")
        if kind == "substance":
            _bump_saved_date(slug, today)
            if new_block:
                dates[slug] = today
            else:
                dates.pop(slug, None)
            changed.append(slug)
        else:
            refreshed.append(slug)
        open(path, "w", encoding="utf-8").write(updated)
    kept = {}
    for slug, day in dates.items():
        page = f"tools/{slug}.html"
        if os.path.exists(page) and "<!--vf:facts-->" in open(page, encoding="utf-8").read():
            kept[slug] = day
    if kept != _load_dates():
        _save_dates(kept)
    print(
        f"verified facts: mode {mode}, {len(targets)} in scope, "
        f"{len(changed)} wording changes, {len(refreshed)} date stamps refreshed, {len(skipped)} skipped"
    )
    return {
        "mode": mode,
        "targets": targets,
        "changed": changed,
        "refreshed": refreshed,
        "skipped": skipped,
        "missing": missing,
        "rendered": rendered,
    }


def main():
    # build_extras rewrites the whole sitemap on process exit. A targeted run
    # must not do that. The check looks at argv when the process exits.
    if "scripts/" not in (sys.argv[0] or ""):
        sys.argv[0] = "scripts/" + sys.argv[0]
    run()


if __name__ == "__main__":
    main()
