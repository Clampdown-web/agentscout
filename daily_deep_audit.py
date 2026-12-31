#!/usr/bin/env python3
"""Local site audit for the built HTML.

Fails when tools/lovable.html is missing the 25 AI Agent Packs section,
when that section is duplicated, or when the page lost its nav, footer,
JSON-LD, or the $35/$119/$349 Stripe Payment Links. The Lovable nav must
match the other tool pages and must not carry neon pills.
Also checks the Bot Store still carries those same Payment Links.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOVABLE = ROOT / "tools" / "lovable.html"
STORE = ROOT / "bot-store" / "index.html"
SECTION_ID = "lovable-agent-packs"
# $35 and $119 packs open the Bot Store delivery section. The all-25 pack
# still uses its Stripe Payment Link. The Bot Store page keeps every Payment Link.
PACK_LINKS = (
    "../bot-store/#ai-agent-packs",
    "https://buy.stripe.com/28E9AUdhpfVZ0OxbHJe7m0d",
)
STRIPE = (
    "https://buy.stripe.com/00w6oI0uDaBF8gZ5jle7m09",
    "https://buy.stripe.com/9B600kfpx4dhbtb8vxe7m0a",
    "https://buy.stripe.com/28E9AUdhpfVZ0OxbHJe7m0d",
)
PRICES = ("$35", "$119", "$349")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--predeploy" in args or "--live" in args:
        sys.path.insert(0, str(ROOT / "scripts"))
        import morning_audit
        return morning_audit.main(args)
    bad: list[str] = []
    follower = _follower_row_problems()
    bad.extend(follower)
    pack_bad, pack_pass = _pack_page_problems()
    bad.extend(pack_bad)
    chrome = _chrome_checks()
    ops = _ops_checks()
    named = chrome + ops
    bad.extend(label for ok, label in named if not ok)
    passes = [label for ok, label in named if ok] + pack_pass
    import build_seo_new
    pill = build_seo_new.header_pill_problems()
    bad.extend(pill)
    if not pill:
        passes.append("header nav has one free-tools.html link and no duplicate nav pills")
    redirect_nav = build_seo_new.redirect_chrome_problems()
    bad.extend(redirect_nav)
    if not redirect_nav:
        passes.append("redirect pages that have a nav match index.html")
    if not follower:
        passes.append("follower rows are fetched for their own day when the sprint tracker is present")
    scroll = _scroll_button_problems()
    bad.extend(scroll)
    if not scroll:
        passes.append("portrait scroll buttons stay available at max-width 640px")
    gutter = _phone_column_padding_problems()
    bad.extend(gutter)
    if not gutter:
        passes.append("phone portrait keeps symmetric horizontal padding on main.wrap, .wrap, and .layout")
    script_bad, script_pass = _shared_script_problems()
    bad.extend(script_bad)
    passes.extend(script_pass)
    req_bad, req_pass = _requirements_audit()
    bad.extend(req_bad)
    passes.extend(req_pass)
    sync = _counts_sync_problems()
    bad.extend(sync)
    if not sync:
        passes.append("counts_sync")
    _report(bad, passes)
    return 1 if bad else 0


def _follower_row_problems() -> list[str]:
    """Fail a sprint-tracker row that was copied forward instead of fetched that day."""
    path = ROOT / "data" / "30-day-sprint-tracker.json"
    if not path.is_file():
        print("sprint tracker: not present, follower-row check skipped")
        return []
    sys.path.insert(0, str(ROOT / "scripts"))
    import sync_x_followers

    try:
        tracker = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"data/30-day-sprint-tracker.json is not valid JSON ({exc})"]
    return [f"sprint tracker: {line}" for line in sync_x_followers.audit_tracker(tracker)]


def _walk_types(node, found: list) -> None:
    if isinstance(node, dict):
        kind = node.get("@type")
        if isinstance(kind, str):
            found.append((kind, node))
        elif isinstance(kind, list):
            for item in kind:
                if isinstance(item, str):
                    found.append((item, node))
        for value in node.values():
            _walk_types(value, found)
    elif isinstance(node, list):
        for item in node:
            _walk_types(item, found)


def _chrome_checks() -> list[tuple[bool, str]]:
    """One result per Lovable section fact and per Bot Store Payment Link."""
    checks: list[tuple[bool, str]] = []
    if not LOVABLE.is_file():
        checks.append((False, "tools/lovable.html missing"))
        return checks
    page = LOVABLE.read_text(encoding="utf-8")
    section_count = page.count(f'id="{SECTION_ID}"')
    checks.append((section_count == 1, f"tools/lovable.html has {section_count} 25 AI Agent Packs sections, expected 1" if section_count != 1 else "tools/lovable.html has exactly one 25 AI Agent Packs section"))
    h2 = len(re.findall(r"<h2[^>]*>\s*25 AI Agent Packs\s*</h2>", page))
    checks.append((h2 == 1, f"tools/lovable.html has {h2} '25 AI Agent Packs' headings, expected 1" if h2 != 1 else "tools/lovable.html has one 25 AI Agent Packs heading"))
    checks.append(("25 AI Agent Packs" in page, "tools/lovable.html includes the 25 AI Agent Packs section"))
    marked = re.search(r"<!--lovable-agent-packs-->.*?<!--/lovable-agent-packs-->", page, re.S)
    block = marked.group(0) if marked else ""
    checks.append((bool(block), "tools/lovable.html has the marked 25 AI Agent Packs section"))
    for price in PRICES:
        checks.append((bool(block) and price in block, f"25 AI Agent Packs section includes {price}"))
    for url in PACK_LINKS:
        count = block.count(url) if block else 0
        ok = count >= 1 if url.startswith("../bot-store/") else count == 1
        checks.append((ok, f"25 AI Agent Packs section includes {url} once"))
    checks.append(("application/ld+json" in page, "tools/lovable.html has JSON-LD"))
    checks.append(("SoftwareApplication" in page, "tools/lovable.html has SoftwareApplication JSON-LD"))
    nav = re.search(r"<nav\b[^>]*>.*?</nav>", page, re.S)
    checks.append((bool(nav), "tools/lovable.html has the sitewide nav"))
    checks.append((bool(nav) and "npill" not in nav.group(0), "tools/lovable.html nav has no neon pills"))
    ref = ROOT / "tools" / "corpusiq.html"
    ref_nav = None
    if ref.is_file():
        ref_match = re.search(r"<nav\b[^>]*>.*?</nav>", ref.read_text(encoding="utf-8"), re.S)
        ref_nav = ref_match.group(0) if ref_match else None
    checks.append((
        bool(nav) and bool(ref_nav) and nav.group(0) == ref_nav,
        "tools/lovable.html nav matches the standard tools/*.html nav",
    ))
    foot = re.search(r"<footer\b[^>]*>.*?</footer>", page, re.S)
    checks.append((bool(foot), "tools/lovable.html has the sitewide footer"))
    checks.append((bool(foot) and "bot-store/" in foot.group(0), "tools/lovable.html footer links to the Bot Store"))
    if not STORE.is_file():
        checks.append((False, "bot-store/index.html missing"))
        return checks
    store = STORE.read_text(encoding="utf-8")
    for url in STRIPE:
        checks.append((url in store, f"bot-store/index.html includes Stripe Payment Link {url}"))
    checks.append(('id="ai-agent-packs"' in store, "bot-store/index.html has #ai-agent-packs"))
    return checks


def _ops_checks() -> list[tuple[bool, str]]:
    """Artifact cache-buster, template total, and the submit category contract.

    The cache buster comes from data/anim_state.json and tools.json. It is not
    recomputed from today's date or from the count already on the live site.
    """
    sys.path.insert(0, str(ROOT / "scripts"))
    import publish_gate
    from build_bot_templates import template_count_agreement

    checks: list[tuple[bool, str]] = []
    animation = publish_gate.artifact_animation_problems(ROOT)
    if animation:
        checks.extend((False, item) for item in animation)
    else:
        checks.append((True, "animation cache-buster matches anim_state and the local catalog"))
    products = publish_gate.product_snapshot_problems(ROOT)
    if products:
        checks.extend((False, item) for item in products)
    else:
        checks.append((True, "list_packages snapshot matches api/products.json"))
    parts = template_count_agreement()
    label = (
        f"bot templates {parts['total']} "
        f"(built-in {parts['builtin']} + community {parts['community']})"
    )
    if parts["missing"] or parts["page"] != parts["total"] or parts["total"] < 1:
        missing = ", ".join(parts["missing"][:5])
        checks.append((False, f"{label} but the page has {parts['page']} rows" + (f" missing {missing}" if missing else "")))
    else:
        checks.append((True, label))
    submit = ROOT / "submit.html"
    select = ""
    if submit.is_file():
        match = re.search(r'<select id="category"[^>]*>.*?</select>', submit.read_text(encoding="utf-8"), re.S)
        select = match.group(0) if match else ""
    options = re.findall(r'<option\b([^>]*)>(.*?)</option>', select, re.S) if select else []
    values = []
    for attrs, text in options:
        value = ""
        found = re.search(r'value="([^"]*)"', attrs)
        if found:
            value = html.unescape(found.group(1)).strip()
        if not value:
            value = html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
        values.append(value)
    if not select or not values or any(not value for value in values):
        checks.append((False, 'submit.html is missing <select id="category"> option values'))
    else:
        checks.append((True, f'submit.html <select id="category"> has {len(values)} option values'))
    catalog = ROOT / "categories.json"
    try:
        published = json.loads(catalog.read_text(encoding="utf-8")) if catalog.is_file() else None
    except json.JSONDecodeError:
        published = None
    if published != values or not values:
        checks.append((False, "categories.json does not match the submit category option values"))
    else:
        checks.append((True, f"categories.json lists {len(values)} submit categories"))
    return checks


def _pack_page_problems() -> tuple[list[str], list[str]]:
    """Every role pack page shows its verification date and Product + HowTo JSON-LD."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from agent_pack_catalog import AGENTS
    from start_here import GUIDE_LINE, SETUP_LINE, tested_line, verified_on, works_with_for_zip

    problems = []
    passes: list[str] = []
    zip_root = ROOT / "bot-packages" / "25-agent-packs" / "zips"
    for agent in AGENTS:
        rel = f"bot-store/{agent['slug']}/index.html"
        page = ROOT / "bot-store" / agent["slug"] / "index.html"
        if not page.is_file():
            problems.append(f"{rel} missing")
            continue
        page_html = page.read_text(encoding="utf-8")
        tested = tested_line(agent["slug"])
        if not tested:
            problems.append(f"{rel} has no successful verification, so it cannot show Tested on")
        elif tested not in page_html:
            problems.append(f"{rel} missing {tested}")
        works = works_with_for_zip(zip_root / f"{agent['slug']}.zip")
        if not works:
            problems.append(f"{rel} ZIP does not support a Works with line")
        elif works not in page_html:
            problems.append(f"{rel} missing {works}")
        if GUIDE_LINE not in page_html:
            problems.append(f"{rel} missing {GUIDE_LINE}")
        meta = re.search(r'<meta name="description" content="([^"]*)"', page_html)
        if not meta or not html.unescape(meta.group(1)).startswith(SETUP_LINE):
            problems.append(f"{rel} description does not start with the 10-minute line")
        if f'class="pack-setupline">{SETUP_LINE}' not in page_html:
            problems.append(f"{rel} visible description does not start with the 10-minute line")
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page_html, re.S)
        typed: list[tuple[str, dict]] = []
        for block in blocks:
            try:
                data = json.loads(block)
            except json.JSONDecodeError as exc:
                problems.append(f"{rel} JSON-LD is not valid JSON ({exc})")
                continue
            _walk_types(data, typed)
        products = [node for kind, node in typed if kind == "Product"]
        howtos = [node for kind, node in typed if kind == "HowTo"]
        day = verified_on(agent["slug"])
        if len(products) != 1:
            problems.append(f"{rel} has {len(products)} Product JSON-LD nodes")
        else:
            if products[0].get("dateModified") != day:
                problems.append(f"{rel} Product dateModified is {products[0].get('dateModified')!r}, verification date is {day!r}")
            offer = products[0].get("offers") or {}
            if isinstance(offer, dict) and "priceValidUntil" in offer and offer.get("priceValidUntil") != day:
                problems.append(f"{rel} Offer priceValidUntil is {offer.get('priceValidUntil')!r}")
        if len(howtos) != 1:
            problems.append(f"{rel} has {len(howtos)} HowTo JSON-LD nodes")
        else:
            steps = howtos[0].get("step") or []
            if not isinstance(steps, list) or len(steps) < 4:
                problems.append(f"{rel} HowTo has {0 if not isinstance(steps, list) else len(steps)} steps")
            else:
                names = [step.get("name") for step in steps if isinstance(step, dict)]
                for required in ("Import the template", "Connect tools", "Run the first task"):
                    if required not in names:
                        problems.append(f"{rel} HowTo missing step {required}")
                for step in steps:
                    if not isinstance(step, dict) or step.get("@type") != "HowToStep" or not step.get("text"):
                        problems.append(f"{rel} HowTo step is missing @type HowToStep or text")
                        break
        if not any(item.startswith(rel) for item in problems):
            passes.append(f"{rel} Tested on, Product dateModified, and HowTo")
    for rel in ("bot-store/index.html", "bot-templates/index.html"):
        path = ROOT / rel
        if not path.is_file():
            problems.append(f"{rel} missing")
            continue
        text = path.read_text(encoding="utf-8")
        before = len(problems)
        shown = text.count("Tested on ")
        if shown < 25:
            problems.append(f"{rel} shows {shown} Tested on lines, expected 25")
        if text.count(GUIDE_LINE) < 25:
            problems.append(f"{rel} is missing the START HERE mention on a pack card")
        if text.count(SETUP_LINE) < 25:
            problems.append(f"{rel} is missing the 10-minute line on a pack card")
        if len(problems) == before:
            passes.append(f"{rel} shows Tested on, START HERE, and the 10-minute line")
    return problems, passes


def _brace_span(text: str, open_at: int) -> tuple[str, int]:
    """Return the inside of the brace that starts at open_at, and the index after its close."""
    depth = 0
    i = open_at
    while i < len(text):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_at + 1:i], i + 1
        i += 1
    return text[open_at + 1:], len(text)


def _rule_hides_scrollbtns(body: str) -> bool:
    """True when this already-matched max-width:640px block hides .scrollbtns."""
    i = 0
    while i < len(body):
        brace = body.find("{", i)
        if brace < 0:
            return False
        sel = body[i:brace]
        inner, nxt = _brace_span(body, brace)
        head = sel.strip()
        if head.startswith("@media") or head.startswith("@supports"):
            if _rule_hides_scrollbtns(inner):
                return True
        elif ".scrollbtns" in sel and re.search(r"display\s*:\s*none\b", inner, re.I):
            return True
        i = nxt
    return False


def _media_hides_scrollbtns(css: str) -> bool:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    i = 0
    while True:
        match = re.search(r"@media\b", css[i:])
        if not match:
            return False
        start = i + match.start()
        brace = css.find("{", start)
        if brace < 0:
            return False
        header = css[start:brace]
        body, end = _brace_span(css, brace)
        if re.search(r"max-width\s*:\s*640px", header, re.I) and _rule_hides_scrollbtns(body):
            return True
        i = end


def _scroll_button_problems() -> list[str]:
    """Fail if phone portrait hides .scrollbtns again, or the kept exceptions disappear."""
    problems: list[str] = []
    css_path = ROOT / "styles.css"
    if not css_path.is_file():
        return ["styles.css missing; cannot check portrait scroll buttons"]
    css = re.sub(r"/\*.*?\*/", "", css_path.read_text(encoding="utf-8"), flags=re.S)
    if not re.search(r"@media\s+print\s*\{[^}]*\.scrollbtns\s*\{[^}]*display\s*:\s*none\b", css):
        problems.append("styles.css print rule no longer hides .scrollbtns")
    if not re.search(r"@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)\s*\{[^}]*\.scrollbtn\s*\{[^}]*transition\s*:\s*none\b", css):
        problems.append("styles.css lost prefers-reduced-motion on .scrollbtn")
    if not re.search(r"body:has\(\.lb-board\)\s+\.scrollbtns\s*\{[^}]*display\s*:\s*none\b", css):
        problems.append("styles.css no longer hides .scrollbtns on body:has(.lb-board)")
    literal = re.compile(
        r"@media[^{]{0,200}max-width\s*:\s*640px[^{]{0,120}\{[^}]{0,500}\.scrollbtns\s*\{[^}]{0,200}display\s*:\s*none\b",
        re.I | re.S,
    )
    skip = {".git", "node_modules", "preview", "pagefind", "assets"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        if path.suffix.lower() not in {".css", ".js", ".html"}:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if ".scrollbtns" not in text or "640" not in text:
            continue
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix.lower() == ".css" and _media_hides_scrollbtns(text):
            problems.append(f"{rel} hides .scrollbtns at max-width:640px")
        elif literal.search(re.sub(r"/\*.*?\*/", "", text, flags=re.S)):
            problems.append(f"{rel} hides .scrollbtns at max-width:640px")
    js_path = ROOT / "app.js"
    if js_path.is_file():
        js = js_path.read_text(encoding="utf-8")
        block = re.search(r"/\* Scroll buttons.*?\}\)\(\);", js, re.S)
        chunk = block.group(0) if block else ""
        if not chunk or "scrollbtn up" not in chunk or "scrollbtn down" not in chunk:
            problems.append("app.js no longer creates the up/down scroll buttons")
        else:
            # A width check before the buttons are inserted skips them on phones.
            # The handler may still use matchMedia(640) after appendChild to reveal
            # the same buttons while the page is scrolling.
            created = chunk.find("appendChild")
            gate = re.search(
                r"innerWidth\s*[<]=?\s*640|matchMedia\(\s*[\"'][^\"']*max-width\s*:\s*640px",
                chunk,
            )
            if gate and (created < 0 or gate.start() < created):
                problems.append("app.js skips scroll buttons at max-width 640px")
    return problems


_COLUMN_CLASS = re.compile(r"\.(?:wrap|layout)(?![A-Za-z0-9_-])")


def _split_top(text: str, sep: str) -> list[str]:
    """Split on sep outside (), [], {} and quotes."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    quote = ""
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\":
                if i + 1 < len(text):
                    buf.append(text[i + 1])
                    i += 2
                    continue
            elif ch == quote:
                quote = ""
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            if depth:
                depth -= 1
            buf.append(ch)
        elif ch == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def _skip_group(text: str, open_at: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    i = open_at
    while i < len(text):
        if text[i] == open_ch:
            depth += 1
        elif text[i] == close_ch:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(text)


def _last_compound(selector: str) -> str:
    """Subject of a complex selector: the compound after the last top-level combinator."""
    s = selector.strip()
    depth = 0
    last = 0
    i = 0
    while i < len(s):
        ch = s[i]
        if ch in "([":
            depth += 1
        elif ch in ")]":
            if depth:
                depth -= 1
        elif depth == 0 and ch in ">+~":
            last = i + 1
        elif depth == 0 and ch.isspace():
            j = i + 1
            while j < len(s) and s[j].isspace():
                j += 1
            if j < len(s) and s[j] not in ">+~),":
                last = j
            i = j
            continue
        i += 1
    return s[last:].strip()


def _compound_targets_column(compound: str) -> bool:
    """True when this compound's own element is main.wrap, .wrap, or .layout.

    :is() and :where() count when any argument's subject matches. Classes inside
    :has() or :not() do not: those are not the element receiving the declarations.
    """
    i = 0
    own: list[str] = []
    while i < len(compound):
        if compound.startswith(":is(", i) or compound.startswith(":where(", i):
            paren = compound.find("(", i)
            end = _skip_group(compound, paren, "(", ")")
            inner = compound[paren + 1:end - 1]
            for arg in _split_top(inner, ","):
                if _selector_targets_column(arg.strip()):
                    return True
            i = end
            continue
        if compound.startswith("::", i):
            break
        if compound[i] == ":":
            j = i + 1
            while j < len(compound) and (compound[j].isalnum() or compound[j] == "-"):
                j += 1
            if j < len(compound) and compound[j] == "(":
                i = _skip_group(compound, j, "(", ")")
            else:
                i = j
            continue
        if compound[i] == "[":
            i = _skip_group(compound, i, "[", "]")
            continue
        own.append(compound[i])
        i += 1
    return bool(_COLUMN_CLASS.search("".join(own)))


def _selector_targets_column(selector: str) -> bool:
    for part in _split_top(selector, ","):
        part = part.strip()
        if not part or part.startswith("@") or part.startswith(("from", "to")):
            continue
        if _compound_targets_column(_last_compound(part)):
            return True
    return False


def _pad_tokens(value: str) -> list[str]:
    value = re.sub(r"\s*!important\s*$", "", value.strip(), flags=re.I)
    tokens: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in value:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch.isspace() and depth == 0:
            if buf:
                tokens.append("".join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        tokens.append("".join(buf))
    return tokens


def _norm_pad(token: str) -> str:
    token = re.sub(r"\s+", "", token.lower())
    for name in ("left", "right", "inline-start", "inline-end"):
        token = token.replace(f"safe-area-inset-{name}", "safe-area-inset")
    return token


def _declarations_only(inner: str) -> str:
    """Drop nested rule blocks so a child's padding is not the parent's."""
    out: list[str] = []
    i = 0
    while i < len(inner):
        brace = inner.find("{", i)
        if brace < 0:
            out.append(inner[i:])
            break
        chunk = inner[i:brace]
        semi = chunk.rfind(";")
        out.append(chunk[:semi + 1] if semi >= 0 else "")
        _, nxt = _brace_span(inner, brace)
        i = nxt
    return "".join(out)


def _padding_is_asymmetric(inner: str) -> bool:
    """True when this declaration block sets padding-right differently from padding-left.

    A shorthand that sets both sides the same value is symmetric. Matching
    padding-left and padding-right (including each side's own safe-area inset)
    is symmetric. padding-right alone is the portrait gutter that shifts the column.
    """
    left = None
    right = None
    saw_right = False
    for decl in _split_top(_declarations_only(inner), ";"):
        if ":" not in decl:
            continue
        prop, _, val = decl.partition(":")
        prop = prop.strip().lower()
        tokens = [_norm_pad(tok) for tok in _pad_tokens(val)]
        if not tokens:
            continue
        if prop in {"padding-left", "padding-inline-start"}:
            left = tokens[0]
        elif prop in {"padding-right", "padding-inline-end"}:
            right = tokens[0]
            saw_right = True
        elif prop == "padding-inline":
            left = tokens[0]
            right = tokens[1] if len(tokens) > 1 else tokens[0]
            saw_right = True
        elif prop == "padding":
            if len(tokens) == 1:
                left = right = tokens[0]
            elif len(tokens) == 2 or len(tokens) == 3:
                left = right = tokens[1]
            else:
                right = tokens[1]
                left = tokens[3]
            saw_right = True
    if not saw_right:
        return False
    return left is None or left != right


def _collect_asymmetric_column_padding(body: str, in_phone: bool, hits: list[str]) -> None:
    i = 0
    while i < len(body):
        brace = body.find("{", i)
        if brace < 0:
            return
        sel = body[i:brace]
        inner, nxt = _brace_span(body, brace)
        head = sel.strip()
        if head.startswith("@media"):
            phone = in_phone or bool(re.search(r"max-width\s*:\s*640px", head, re.I))
            _collect_asymmetric_column_padding(inner, phone, hits)
        elif head.startswith(("@supports", "@layer", "@container", "@scope")):
            _collect_asymmetric_column_padding(inner, in_phone, hits)
        elif in_phone and _selector_targets_column(head) and _padding_is_asymmetric(inner):
            snippet = re.sub(r"\s+", " ", head).strip()[:140]
            if snippet not in hits:
                hits.append(snippet)
        i = nxt


def _asymmetric_column_padding(css: str) -> list[str]:
    """Selectors inside max-width:640px that pad main.wrap, .wrap, or .layout on the right only."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    hits: list[str] = []
    i = 0
    while True:
        match = re.search(r"@media\b", css[i:])
        if not match:
            return hits
        start = i + match.start()
        brace = css.find("{", start)
        if brace < 0:
            return hits
        header = css[start:brace]
        body, end = _brace_span(css, brace)
        phone = bool(re.search(r"max-width\s*:\s*640px", header, re.I))
        _collect_asymmetric_column_padding(body, phone, hits)
        i = end


def _phone_column_padding_problems() -> list[str]:
    """Fail if a max-width:640px rule adds asymmetric padding-right to the content column.

    Symmetric padding (the 16px .wrap inset, and the leaderboard's equal 8px sides)
    stays allowed. Short-landscape gutter lives under max-height, not this query.
    """
    problems: list[str] = []
    skip = {".git", "node_modules", "preview", "pagefind", "assets"}
    phone = re.compile(r"max-width\s*:\s*640px", re.I)
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        if path.suffix.lower() not in {".css", ".js", ".html"}:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if not phone.search(text):
            continue
        if "padding-right" not in text and "padding:" not in text and "padding-inline" not in text:
            continue
        rel = path.relative_to(ROOT).as_posix()
        for selector in _asymmetric_column_padding(text):
            problems.append(
                f"{rel} adds asymmetric padding-right to {selector} inside max-width:640px"
            )
    return problems


# share.js is intentionally absent on pages that have no Share button.
# build_share.py documents submit, 404, privacy, and saved. The same pass
# does not cover sponsor, how-it-started, the video hub, launch notes, or the Bot Store.
# Those pages still have to load app.js, consent.js, and track.js.
SHARE_JS_OPTIONAL_FILES = {
    "404.html",
    "submit.html",
    "saved.html",
    "privacy.html",
    "refunds.html",
    "how-it-started.html",
}
# Prompt pages copy a link with their own button. Guide hubs have no share button.
# Both match main: app.js, consent.js, and track.js, and not share.js.
SHARE_JS_OPTIONAL_PREFIXES = ("videos/", "launches/", "bot-store/", "prompts/", "guides/")


def _share_js_optional(rel: str) -> bool:
    return rel in SHARE_JS_OPTIONAL_FILES or rel.startswith(SHARE_JS_OPTIONAL_PREFIXES)


def _shared_scripts_exempt(rel: str, text: str) -> bool:
    """Same exceptions as build_tasks.shared_scripts_exempt.

    Redirect stubs (meta refresh or location.replace, including mcp/link-status.html,
    which keeps a one-line main before it refreshes), raw fragments (data/, stats.js.html),
    the OG card (og.html), preview/, and private reports under r/ are not production pages.
    """
    if rel.startswith(("preview/", "node_modules/", "app/", "data/", "r/", "tools/report-kit/")) or rel in ("og.html", "stats.js.html"):
        return True
    if rel in ("outreach-tracker.html",) and "app.js?v=" not in text:
        return True
    head = text[:8000]
    if 'http-equiv="refresh"' in head or "location.replace(" in head:
        return True
    low = text[:800].lower()
    if "<html" not in low and "<!doctype" not in low:
        return True
    return False


def _shared_script_problems() -> tuple[list[str], list[str]]:
    """Every production page loads app.js, consent.js, track.js, and share.js at the site cache-bust.

    Whole-page exceptions (none of the four) live in _shared_scripts_exempt and match
    build_tasks.shared_scripts_exempt: redirect stubs, raw fragments, and the OG card.
    share.js alone is optional only for SHARE_JS_OPTIONAL_FILES and SHARE_JS_OPTIONAL_PREFIXES.
    Bot template pages use the sibling form: app.js, deferred consent.js, deferred track.js,
    then share.js without defer, and the same styles.css?v= link.
    """
    # Do not import build_tasks: that imports build_extras, which rebuilds the search index on exit.
    version_match = re.search(r'^ASSET_V = "(\d+)"', (ROOT / "build_tasks.py").read_text(encoding="utf-8"), re.M)
    version = version_match.group(1) if version_match else ""
    problems: list[str] = []
    if not version:
        return ["build_tasks.py is missing ASSET_V"], []
    checked = 0
    skip_dirs = {".git", "node_modules", "pagefind", "preview"}
    names = ("app.js", "consent.js", "track.js", "share.js")
    for path in ROOT.rglob("*.html"):
        if not path.is_file() or any(part in skip_dirs for part in path.parts):
            continue
        rel = path.relative_to(ROOT).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            problems.append(f"{rel} could not be read ({exc})")
            continue
        if _shared_scripts_exempt(rel, text):
            continue
        checked += 1
        required = ["app.js", "consent.js", "track.js"]
        if not _share_js_optional(rel):
            required.append("share.js")
        missing = []
        positions = []
        # Homepage still defers consent/track/share/generate until after first paint.
        # app.js itself has to be a real tag: the menu button is dead without it,
        # and it must not also sit in the after-paint list (that binds the menu twice).
        late = rel == "index.html" and "dispatchEvent(new Event(\"as-scripts\"))" in text
        if rel == "index.html":
            if not re.search(r'<script\b[^>]*\bsrc="app\.js\?v=' + re.escape(version) + r'"[^>]*>\s*</script>', text):
                problems.append(f"{rel} menu toggle must load app.js?v={version} as a script tag")
            if re.search(r'var urls=\[[^\]]*"app\.js\?v=', text):
                problems.append(f"{rel} loads app.js twice (script tag and after-paint list)")
        for name in required:
            if late:
                found = re.search(rf'{re.escape(name)}\?v={version}', text)
            else:
                # defer may sit before or after src. The build writes defer first.
                found = re.search(
                    rf'<script\b[^>]*\bsrc="[^"]*{re.escape(name)}\?v={version}"[^>]*>\s*</script>',
                    text,
                    re.I,
                )
                if found and name in ("consent.js", "track.js") and not re.search(r"\bdefer\b", found.group(0), re.I):
                    found = None
            if not found:
                missing.append(f"{name}?v={version}")
            else:
                positions.append(found.start())
        if missing:
            problems.append(f"{rel} missing shared script(s): {', '.join(missing)}")
            continue
        if positions != sorted(positions):
            problems.append(f"{rel} shared scripts are out of order (expected {', '.join(names)})")
        if rel.startswith("bot-templates/"):
            sheet = f'<link rel="stylesheet" href="../styles.css?v={version}">'
            if sheet not in text:
                problems.append(f"{rel} stylesheet is not {sheet}")
    if problems:
        return problems, []
    return [], [f"shared scripts app.js, consent.js, track.js, share.js ?v={version} on {checked} production pages"]


class _ScanUnavailable(Exception):
    """pip-audit / OSV could not be reached. The audit warns and continues."""


class _PinError(Exception):
    """A requirement could be resolved and does not meet its pin."""


def _requirements_audit() -> tuple[list[str], list[str]]:
    """Pin check is local. A vulnerability hit fails. A dead network only warns."""
    path = ROOT / "requirements.txt"
    if not path.is_file():
        return ["requirements.txt is missing"], []
    text = path.read_text(encoding="utf-8")
    problems: list[str] = []
    if not re.search(r"(?im)^pillow\s*==\s*13\.0\.0\b", text):
        problems.append("requirements.txt must pin pillow==13.0.0")
    for name in ("lxml", "requests", "cairosvg", "playwright"):
        if not re.search(rf"(?im)^{name}\s*==\s*\d", text):
            problems.append(f"requirements.txt must pin {name} to an exact version")
    if problems:
        return problems, []
    try:
        findings = _pip_audit(path)
        if findings is None:
            findings = _osv_audit(text)
    except _PinError as exc:
        return [str(exc)], []
    except _ScanUnavailable as exc:
        print(f"WARN dependency scan skipped (network unavailable: {exc})", file=sys.stderr)
        return [], ["requirements.txt pins pillow==13.0.0; vulnerability scan skipped because the database was unreachable"]
    # TEMPORARY (TASK-62): pillow 13.0.0 carries CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9.
    # The fix is pillow 13.1.0, which is not on PyPI yet. security.yml already ignores
    # that one CVE. Drop this filter when requirements.txt pins 13.1.0.
    ignored = {"CVE-2026-137940", "GHSA-rr9w-vmjp-9cg9"}
    kept = []
    skipped = []
    for item in findings:
        if any(token in item for token in ignored) and "pillow" in item and "13.0.0" in item:
            skipped.append(item)
            continue
        kept.append(item)
    if kept:
        return kept, []
    if skipped:
        return [], ["requirements.txt pins pillow==13.0.0; temporary ignore for CVE-2026-137940"]
    return [], ["requirements.txt pins pillow==13.0.0 and the vulnerability scan reports no known issues"]


def _pip_audit(path: Path) -> list[str] | None:
    """Run pip-audit when it is installed. None means try the OSV fallback."""
    commands = []
    exe = shutil.which("pip-audit")
    if exe:
        commands.append([exe])
    commands.append([sys.executable, "-m", "pip_audit"])
    saw_tool = False
    for command in commands:
        try:
            proc = subprocess.run(
                command + ["-r", str(path), "--format", "json", "--progress-spinner", "off"],
                capture_output=True,
                text=True,
                timeout=90,
            )
        except FileNotFoundError:
            continue
        except subprocess.TimeoutExpired as exc:
            raise _ScanUnavailable("pip-audit timed out") from exc
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        if "No module named pip_audit" in combined or "No module named 'pip_audit'" in combined:
            continue
        saw_tool = True
        findings = _pip_audit_findings(proc.stdout)
        if findings:
            return findings
        if proc.returncode == 0:
            return []
        if proc.returncode == 1:
            return ["pip-audit reported a vulnerability in requirements.txt"]
        if _network_failure(proc.stderr or ""):
            detail = (proc.stderr or "").strip().splitlines()
            raise _ScanUnavailable(detail[-1][:200] if detail else f"pip-audit exited {proc.returncode}")
        raise _ScanUnavailable(f"pip-audit exited {proc.returncode}")
    if not saw_tool:
        return None
    return None


def _pip_audit_findings(stdout: str) -> list[str]:
    raw = (stdout or "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    deps = data.get("dependencies") if isinstance(data, dict) else data
    if not isinstance(deps, list):
        return []
    findings = []
    for dep in deps:
        if not isinstance(dep, dict):
            continue
        name = dep.get("name") or "dependency"
        version = dep.get("version") or ""
        for vuln in dep.get("vulns") or []:
            if isinstance(vuln, dict):
                ident = vuln.get("id") or vuln.get("aliases") or "vulnerability"
            else:
                ident = str(vuln)
            findings.append(f"requirements.txt vulnerability: {name} {version} {ident}")
    return findings


def _network_failure(text: str) -> bool:
    lowered = text.lower()
    markers = (
        "name or service not known",
        "temporary failure in name resolution",
        "nodename nor servname",
        "network is unreachable",
        "failed to establish",
        "connection refused",
        "connection aborted",
        "connection reset",
        "timed out",
        "timeout",
        "urlopen error",
        "max retries exceeded",
        "could not connect",
        "certificate verify failed",
    )
    return any(marker in lowered for marker in markers)


def _requirement_rows(text: str) -> list[tuple[str, str]]:
    rows = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        match = re.match(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)\s*(.*)$", line)
        if match:
            rows.append((match.group(1), match.group(2).strip()))
    return rows


def _version_key(value: str) -> tuple[int, ...]:
    parts = []
    for piece in value.split("."):
        digits = re.match(r"(\d+)", piece)
        parts.append(int(digits.group(1)) if digits else 0)
    return tuple(parts)


def _version_satisfies(version: str, spec: str) -> bool:
    if spec.startswith("=="):
        return version == spec[2:].strip()
    if spec.startswith(">="):
        return _version_key(version) >= _version_key(spec[2:].strip())
    return not spec


def _osv_audit(text: str) -> list[str]:
    queries = []
    for name, spec in _requirement_rows(text):
        version = _resolve_version(name, spec)
        queries.append({"version": version, "package": {"name": name, "ecosystem": "PyPI"}})
    payload = json.dumps({"queries": queries}).encode("utf-8")
    request = urllib.request.Request(
        "https://api.osv.dev/v1/querybatch",
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "agentscout-daily-deep-audit", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise _ScanUnavailable(exc) from exc
    results = body.get("results") if isinstance(body, dict) else None
    if not isinstance(results, list):
        raise _ScanUnavailable("OSV returned no results list")
    findings = []
    for query, result in zip(queries, results):
        vulns = (result or {}).get("vulns") or []
        for vuln in vulns:
            ident = vuln.get("id") if isinstance(vuln, dict) else str(vuln)
            name = query["package"]["name"]
            findings.append(f"requirements.txt vulnerability: {name} {query['version']} {ident}")
    return findings


def _resolve_version(name: str, spec: str) -> str:
    if spec.startswith("=="):
        return spec[2:].strip()
    request = urllib.request.Request(
        f"https://pypi.org/pypi/{name}/json",
        headers={"User-Agent": "agentscout-daily-deep-audit", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            info = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise _ScanUnavailable(exc) from exc
    latest = str((info.get("info") or {}).get("version") or "")
    if latest and _version_satisfies(latest, spec):
        return latest
    releases = info.get("releases") if isinstance(info, dict) else None
    if isinstance(releases, dict):
        candidates = [version for version in releases if _version_satisfies(version, spec)]
        if candidates:
            return max(candidates, key=_version_key)
    raise _PinError(f"requirements.txt: no PyPI release of {name} satisfies {spec or 'the pin'}")

def _counts_sync_problems() -> list[str]:
    """Live pages must match live api/metrics.json and a recount of live api/tools.json.

    The same rules also run on the built tree, so a local build fails before it is published.
    """
    sys.path.insert(0, str(ROOT / "scripts"))
    import check_counts

    problems: list[str] = []
    try:
        local = check_counts.check_tree()
    except Exception as exc:
        local = [f"counts_sync: local scan failed ({exc})"]
    problems.extend(local)
    problems.extend(check_counts.check_live())
    return problems


def _report(bad: list[str], passes: list[str] | None = None) -> None:
    passes = passes or []
    total = len(bad) + len(passes)
    if bad:
        print(f"daily_deep_audit: {len(passes)}/{total} PASS")
        for line in bad:
            print("FAIL", line)
        return
    print(f"daily_deep_audit: {total}/{total} PASS")
    for line in passes:
        print("PASS", line)


if __name__ == "__main__":
    sys.exit(main())
