"""Site-wide link-list pills.

Turns plain link-navigation lists (ul.guide-list rows and ul.linkpile boxes)
into the same rounded chip pills PR #555 gave the free-tools hub: a grid of
2 equal columns on phones and 3 on wider screens, 10px gaps, and a lone last
pill spanning its row.

Only list markup changes: every href, link text and list attribute is kept.
Left alone on purpose: footers, menus, breadcrumbs, the homepage MCP stat
rows, homepage Browse by guide, image-generator Download/Open links,
directory grids (categories, leaderboard, mcp/status), launches buttons,
sample report pages, bot templates, submit.html, and the free-tools.html
category boxes. Idempotent. Runs as the last HTML pass of build_site.py.
"""
import glob, os, re

PILL_CLASS = "link-pills"
STYLE_ID = "link-pills-style"
STYLE = (
    '<style id="' + STYLE_ID + '">'
    ".link-pills{list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:10px 0 0;padding:0;width:100%;min-width:0;box-sizing:border-box}"
    ".link-pills>li{margin:0;padding:0;min-width:0;display:flex}"
    "main .link-pills>li>a.chip,main .link-pills>li>a.chip.icol,.link-pills>li>a.chip{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;min-width:0;min-height:44px;height:auto;margin:0;padding:7px 8px;font-size:13px;font-weight:400;line-height:1.2;text-align:center;text-decoration:none;white-space:normal;overflow-wrap:break-word;text-wrap:balance;box-sizing:border-box;border-radius:999px;background:var(--card);color:var(--muted);border:1px solid var(--box-line)}"
    "main .link-pills>li>a.chip .ico,.link-pills>li>a.chip .ico{flex:0 0 auto;margin:0}"
    "main .link-pills>li>a.chip.navft,.link-pills>li>a.chip.navft{min-height:44px}"
    "main .link-pills>li>a.chip .npill,.link-pills>li>a.chip .npill{border:0;background:none;padding:0;box-shadow:none}"
    ".link-pills>li:last-child:nth-child(odd){grid-column:1/-1}"
    "@media(min-width:600px){.link-pills{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}main .link-pills>li>a.chip,main .link-pills>li>a.chip.icol,.link-pills>li>a.chip{font-size:14px;padding:8px 16px}.link-pills>li:last-child:nth-child(odd){grid-column:auto}.link-pills>li:last-child:nth-child(3n+1){grid-column:1/-1}}"
    "</style>"
)

SKIP_PREFIXES = (
    "bot-templates/",
    "leaderboard/",
    "mcp/status/",
    "tools/",
    "r/",
    "app/",
    "preview/",
    "node_modules/",
)
SKIP_FILES = {
    "ai-visibility-check.html",
    "mcp-test-report.html",
    "free-tools.html",
    "submit.html",
    "sponsor.html",
}

UL = re.compile(r'<ul\b([^>]*?)class="(guide-list|linkpile|link-pills)"([^>]*)>(.*?)</ul>', re.S)
LI = re.compile(r"<li\b[^>]*>(.*?)</li>", re.S)
A_ONLY = re.compile(r"\s*<a\b[^>]*>.*</a>\s*", re.S)
ANCHOR = re.compile(r"<a\b[^>]*>.*?</a>", re.S)
P_TAG = re.compile(r"<p\b([^>]*)>(.*?)</p>", re.S)
NAV_LABEL = re.compile(
    r"^(other weeks|popular searches|popular with|similar searches|by role|"
    r"related searches|related categories|related|best-of lists|more guides|"
    r"latest agent news|all months|see also|free tools for this|"
    r"free tools from agentscout for .+)(\b[^.]{0,80})?:?$",
    re.I,
)
POPULAR_H2 = re.compile(
    r'(<h2\b[^>]*>Popular searches for .*?</h2>)<p\b[^>]*>(.*?)</p>',
    re.S,
)
CAT_FT = re.compile(r'<p\b[^>]*\bdata-ft="cat"[^>]*>(.*?)</p>', re.S)


def _skip_file(rel):
    return rel in SKIP_FILES or rel.startswith(SKIP_PREFIXES)


def _inside(s, pos, open_tag, close_tag):
    return s.rfind(open_tag, 0, pos) > s.rfind(close_tag, 0, pos)


def _chip(a):
    m = re.match(r"<a\b([^>]*)>", a)
    attrs = m.group(1)
    cm = re.search(r'class="([^"]*)"', attrs)
    if cm:
        if "chip" in cm.group(1).split():
            return a
        new = attrs[: cm.start(1)] + "chip " + cm.group(1) + attrs[cm.end(1) :]
    else:
        new = ' class="chip"' + attrs
    return "<a" + new + ">" + a[m.end() :]


def _convert_items(inner):
    lis = LI.findall(inner)
    if not lis or len(lis) != inner.count("<li"):
        return None
    out = []
    for body in lis:
        if not A_ONLY.fullmatch(body):
            return None
        if re.search(r'class="[^"]*\b(btn|lb-cta)\b', body) or "ig-open" in body or " download" in body:
            return None
        out.append("<li>" + _chip(body.strip()) + "</li>")
    return "".join(out)


def _keep_list(rel, s, start, kind):
    if _inside(s, start, "<footer", "</footer>") or _inside(s, start, "<nav", "</nav>"):
        return True
    before = s[max(0, start - 80) : start]
    window = s[max(0, start - 400) : start]
    if "<!--ci:mcp-->" in before or 'id="ig-out"' in window:
        return True
    if "Browse by guide" in before or 'id="guides-band"' in window:
        return True
    if rel.startswith("news/") and kind != "news-nav":
        # Story pages keep the Latest agent news box; other story lists stay.
        nearby = s[max(0, start - 240) : start + 240]
        if "Latest agent news" not in nearby and "News archive" not in nearby:
            return True
    return False


def _label_and_anchors(inner):
    anchors = ANCHOR.findall(inner)
    if not anchors:
        return None, None
    rest = ANCHOR.sub("", inner)
    rest = re.sub(r"<[^>]+>", " ", rest)
    rest = rest.replace("·", " ").replace("&middot;", " ").replace("&#183;", " ")
    rest = re.sub(r"\s+", " ", rest).strip(" :")
    return rest, anchors


def _pills(anchors):
    items = "".join("<li>" + _chip(a) + "</li>" for a in anchors)
    return '<ul class="' + PILL_CLASS + '">' + items + "</ul>"


def _only_links(inner):
    rest, anchors = _label_and_anchors(inner)
    if not anchors or rest:
        return None
    if any(re.search(r'class="[^"]*\b(btn|lb-cta)\b', a) for a in anchors):
        return None
    return anchors


def apply(rel, s):
    if _skip_file(rel):
        return s
    changed = False
    category = rel.startswith("categories/")

    def ul(m):
        nonlocal changed
        kind = m.group(2)
        if kind == PILL_CLASS:
            items = _convert_items(m.group(4))
            if items is None:
                return m.group(0)
            rebuilt = "<ul" + m.group(1) + 'class="' + PILL_CLASS + '"' + m.group(3) + ">" + items + "</ul>"
            if rebuilt != m.group(0):
                changed = True
            return rebuilt
        if category or _keep_list(rel, s, m.start(), kind):
            return m.group(0)
        items = _convert_items(m.group(4))
        if items is None:
            return m.group(0)
        changed = True
        return "<ul" + m.group(1) + 'class="' + PILL_CLASS + '"' + m.group(3) + ">" + items + "</ul>"

    s = UL.sub(ul, s)

    def para(m):
        nonlocal changed
        if _inside(s, m.start(), "<footer", "</footer>") or _inside(s, m.start(), "<nav", "</nav>"):
            return m.group(0)
        inner = m.group(2)
        if "<p" in inner or "link-pills" in inner or "guide-list" in inner or "linkpile" in inner:
            return m.group(0)
        rest, anchors = _label_and_anchors(inner)
        if not anchors:
            return m.group(0)
        news_nav = rel.startswith("news/") and all(
            ("news.html" in a or "Latest agent news" in a or ">All months<" in a or "News archive" in a or re.search(r'href="[^"]*/"$', a) or "stories" in a)
            for a in anchors
        ) and ("Latest agent news" in inner or "All months" in inner or "News archive" in inner)
        labeled = bool(rest) and bool(NAV_LABEL.match(rest))
        other_weeks = rel.startswith("launches/") and rest.lower() == "other weeks"
        if category and not (rest and rest.lower() == "free tools for this"):
            return m.group(0)
        if not (labeled or news_nav or other_weeks):
            return m.group(0)
        if any(re.search(r'class="[^"]*\b(btn|lb-cta)\b', a) for a in anchors):
            return m.group(0)
        changed = True
        label = f'<p class="linkpile-label">{rest}</p>' if rest else ""
        return label + _pills(anchors)

    def cat_ft(m):
        nonlocal changed
        rest, anchors = _label_and_anchors(m.group(1))
        if not anchors or (rest or "").lower() != "free tools for this":
            return m.group(0)
        changed = True
        return '<p class="linkpile-label">Free tools for this</p>' + _pills(anchors)

    if category:
        s = CAT_FT.sub(cat_ft, s)
    s = P_TAG.sub(para, s)

    def popular(m):
        nonlocal changed
        anchors = _only_links(m.group(2))
        if not anchors:
            return m.group(0)
        changed = True
        return m.group(1) + _pills(anchors)

    if rel.startswith("for/"):
        s = POPULAR_H2.sub(popular, s)

    if ('class="' + PILL_CLASS + '"') in s and STYLE_ID not in s and "</head>" in s:
        s = s.replace("</head>", STYLE + "</head>", 1)
        changed = True
    return s


def run(root="."):
    n = 0
    for f in glob.glob(os.path.join(root, "**", "*.html"), recursive=True):
        rel = os.path.relpath(f, root).replace(os.sep, "/")
        if _skip_file(rel):
            continue
        s = open(f, encoding="utf-8").read()
        t = apply(rel, s)
        if t != s:
            open(f, "w", encoding="utf-8").write(t)
            n += 1
    return n


if __name__ == "__main__":
    print("link pills:", run(), "pages")
