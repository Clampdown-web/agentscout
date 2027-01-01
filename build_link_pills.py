"""Site-wide link-list pills (Dec 31 2026).

Turns the plain link-navigation lists (ul.guide-list rows and ul.linkpile boxes) into the
same rounded chip pills PR #555 gave the free-tools hub: a grid of 2 equal columns on
phones and 3 on wider screens, 10-12px gaps, and a lone last pill spanning its row.

Only list markup changes: every href, link text and list attribute is kept.
Left alone on purpose: footers, menus, breadcrumbs, the homepage MCP stat rows,
image-generator Download/Open links, directory grids (categories, leaderboard,
mcp/status), launches buttons, sample report pages, bot templates, and the
free-tools.html category boxes. Idempotent. Runs as the last HTML pass of build_site.py.
"""
import glob, os, re

PILL_CLASS = "link-pills"
STYLE_ID = "link-pills-style"
STYLE = ('<style id="' + STYLE_ID + '">'
 '.link-pills{list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:10px 0 0;padding:0;width:100%;min-width:0;box-sizing:border-box}'
 '.link-pills>li{margin:0;padding:0;min-width:0;display:flex}'
 'main .link-pills>li>a.chip,main .link-pills>li>a.chip.icol{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;min-width:0;min-height:44px;height:auto;margin:0;padding:7px 10px;font-size:13px;font-weight:400;line-height:1.2;text-align:center;text-decoration:none;white-space:normal;overflow-wrap:break-word;text-wrap:balance;box-sizing:border-box}'
 'main .link-pills>li>a.chip .ico{flex:0 0 auto;margin:0}'
 'main .link-pills>li>a.chip.navft{min-height:44px}'
 'main .link-pills>li>a.chip .npill{border:0;background:none;padding:0;box-shadow:none}'
 '@media(max-width:599px){.link-pills>li:last-child:nth-child(odd){grid-column:1/-1}}'
 '@media(min-width:600px){.link-pills{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}main .link-pills>li>a.chip,main .link-pills>li>a.chip.icol{font-size:14px;padding:8px 16px}.link-pills>li:last-child:nth-child(3n+1){grid-column:1/-1}}'
 '</style>')

SKIP_PREFIXES = ("bot-templates/", "categories/", "leaderboard/", "mcp/status/", "tools/", "r/", "app/", "preview/", "node_modules/")
SKIP_FILES = {"ai-visibility-check.html", "mcp-test-report.html", "free-tools.html", "submit.html"}

UL = re.compile(r'<ul\b([^>]*?)class="(guide-list|linkpile)"([^>]*)>(.*?)</ul>', re.S)
LI = re.compile(r'<li\b[^>]*>(.*?)</li>', re.S)
A_ONLY = re.compile(r'\s*<a\b[^>]*>.*</a>\s*', re.S)
OTHER_WEEKS = re.compile(r'<p class="muted">Other weeks: (.*?)</p>', re.S)


def _skip_file(rel):
    return rel in SKIP_FILES or rel.startswith(SKIP_PREFIXES)


def _in_footer(s, pos):
    return s.rfind("<footer", 0, pos) > s.rfind("</footer>", 0, pos)


def _chip(a):
    m = re.match(r'<a\b([^>]*)>', a)
    attrs = m.group(1)
    cm = re.search(r'class="([^"]*)"', attrs)
    if cm:
        if "chip" in cm.group(1).split():
            return a
        new = attrs[:cm.start(1)] + "chip " + cm.group(1) + attrs[cm.end(1):]
    else:
        new = ' class="chip"' + attrs
    return "<a" + new + ">" + a[m.end():]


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
        b = body.strip()
        out.append("<li>" + _chip(b) + "</li>")
    return "".join(out)


def apply(rel, s):
    if _skip_file(rel):
        return s
    changed = False

    def ul(m):
        nonlocal changed
        if _in_footer(s, m.start()):
            return m.group(0)
        before = s[max(0, m.start() - 40):m.start()]
        if "<!--ci:mcp-->" in before or 'id="ig-out"' in s[max(0, m.start() - 400):m.start()]:
            return m.group(0)
        items = _convert_items(m.group(4))
        if items is None:
            return m.group(0)
        changed = True
        return '<ul' + m.group(1) + 'class="' + PILL_CLASS + '"' + m.group(3) + '>' + items + '</ul>'

    s = UL.sub(ul, s)

    if rel.startswith("launches/"):
        def weeks(m):
            nonlocal changed
            anchors = re.findall(r'<a\b[^>]*>.*?</a>', m.group(1), re.S)
            rest = re.sub(r'<a\b[^>]*>.*?</a>', '', m.group(1), flags=re.S).replace("&middot;", "").replace("·", "").strip()
            if len(anchors) < 2 or rest:
                return m.group(0)
            changed = True
            return ('<p class="muted">Other weeks:</p><ul class="' + PILL_CLASS + '">'
                    + "".join("<li>" + _chip(a) + "</li>" for a in anchors) + "</ul>")
        s = OTHER_WEEKS.sub(weeks, s)

    if PILL_CLASS in s and ('class="' + PILL_CLASS + '"') in s and STYLE_ID not in s and "</head>" in s:
        s = s.replace("</head>", STYLE + "</head>", 1)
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
