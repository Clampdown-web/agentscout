"""Homepage-style main page titles (owner-approved Dec 29 2026).

Every published page's main <h1> uses the homepage hero title look (styles.css,
end of file). This pass wraps the last phrase of each main h1 in
<span class="hl"> so it gets the homepage indigo-to-cyan gradient, and removes
the old flame and red colour from the bot templates index heading.

Idempotent. Only h1 markup changes: wording, badges, icons, links and counts stay.
The homepage (index.html) is never touched.
Run by build_site.py as a final pass; can also run by hand: python3 build_page_titles.py
"""
import glob, html, os, re, sys

H1 = re.compile(r"(<h1\b[^>]*>)(.*?)(</h1>)", re.S)
TOKEN = re.compile(r"""<!--.*?-->|<(?:[^>"']|"[^"]*"|'[^']*')*>|[^<]+""", re.S)
FLAME = re.compile(r"""<svg\b[^>]*\bclass=["']bt-h1-flame["'][^>]*>.*?</svg>""", re.S)
HL_OPEN = '<span class="hl">'
SKIP_DIRS = {".git", "node_modules", "app", "preview", "pagefind", "bot-packages", "data", "notes", "docs", "reports"}
CONNECTORS = {"a", "an", "and", "or", "&", "&amp;", "of", "for", "to", "in", "on", "the", "with", "vs", "vs.",
              "your", "by", "from", "at", "as", "is", "–", "—", "-", "|", "+", "/", "·"}
VOID = {"img", "br", "hr", "input", "source", "wbr", "use", "path", "circle", "rect", "ellipse"}
# Headings with their own designed accent colours are left as they are.
OWN_STYLE = ("pack-brand", "tk-shimmer")


def _skip_subtree(tag, tok):
    if tag == "svg":
        return True
    m = re.search(r"""\bclass\s*=\s*["']([^"']*)["']""", tok)
    classes = set(m.group(1).split()) if m else set()
    if classes & {"ico", "cico", "bt-count"}:
        return True
    return bool(re.search(r"""\bid\s*=\s*["']bt-count["']""", tok))


def _strip_hl(inner):
    # remove only our own wrappers (idempotence)
    while HL_OPEN in inner:
        i = inner.find(HL_OPEN)
        depth, j = 0, -1
        for m in re.finditer(r"<span\b|</span>", inner[i + len(HL_OPEN):]):
            if m.group(0) == "</span>":
                if depth == 0:
                    j = i + len(HL_OPEN) + m.start()
                    break
                depth -= 1
            else:
                depth += 1
        if j < 0:
            break
        inner = inner[:i] + inner[i + len(HL_OPEN):j] + inner[j + 7:]
    return inner


def split_words(inner):
    tokens = TOKEN.findall(inner)
    if "".join(tokens) != inner:
        return None, None
    stack, words = [], []
    for i, tok in enumerate(tokens):
        if tok.startswith("<!--"):
            continue
        if tok.startswith("<"):
            m = re.match(r"<(/)?([a-zA-Z0-9]+)", tok)
            if m:
                closing, tag = m.group(1), m.group(2).lower()
                if closing:
                    for j in range(len(stack) - 1, -1, -1):
                        if stack[j][0] == tag:
                            del stack[j:]
                            break
                elif tag not in VOID and not tok.endswith("/>"):
                    stack.append((tag, _skip_subtree(tag, tok)))
            continue
        if any(skip for _, skip in stack) or "{{" in tok:
            continue
        for w in re.finditer(r"\S+", tok):
            words.append((i, w.start(), w.end(), w.group(0)))
    return tokens, words


def choose_start(ws):
    """Index of the first word of the gradient phrase, or None for white only."""
    n = len(ws)
    if n == 1:
        return 0  # Dec 29 2026 (owner): one-word titles get the full gradient.
    if n < 1:
        return None
    plain = " ".join(ws)
    # Dec 29 2026 (owner): short multi-word titles such as "Latest tools" and "Bot Store"
    # get the gradient on the last word too. Single-word titles get the gradient on the whole word.
    start = None
    # Part after the last colon, when it is a short phrase (like "The AI Agent Directory").
    col = max(i for i, w in enumerate(ws) if w.endswith(":")) if any(w.endswith(":") for w in ws) else -1
    if 0 <= col < n - 1 and 2 <= n - 1 - col <= 4:
        start = col + 1
    if start is None:
        if n == 2:
            start = 1
        elif n <= 4:
            start = n - 2
        else:
            start = n - 3
        if re.fullmatch(r"\(\d[\d,+]*\)", ws[-1]) and start > 1:
            start -= 1  # a trailing year belongs with the phrase before it
    while start < n - 1 and ws[start].lower().strip(",") in CONNECTORS:
        start += 1
    # keep bracketed / quoted phrases together
    for op, cl in (("(", ")"), ("[", "]"), ("“", "”"), ('"', '"')):
        prefix = " ".join(ws[:start])
        if prefix.count(op) > prefix.count(cl):
            k = start - 1
            while k > 0 and op not in ws[k]:
                k -= 1
            if k > 0:
                start = k
            else:
                k = start
                while k < n - 1 and cl not in ws[k]:
                    k += 1
                start = min(k + 1, n - 1)
    if start <= 0:
        start = 0 if n == 1 else 1
    return start


def heading(inner, bot_index=False):
    inner = FLAME.sub("", inner)
    inner = _strip_hl(inner)
    # Dec 29 2026 (owner): the toolkit and Bot Store pack headings get the shared gradient too.
    if "tk-shimmer" in inner:
        inner = inner.replace('class="tk-shimmer"', 'class="hl"')
        return inner
    if "pack-brand" in inner:
        # gradient on the last phrase (role + "Agent"), keeping the existing spans and wording
        if 'class="hl"' not in inner:
            inner = inner.replace('<span class="pack-role">', '<span class="hl"><span class="pack-role">', 1)
            k = inner.rfind("</span>")
            inner = inner[:k + 7] + "</span>" + inner[k + 7:]
        return inner
    tokens, words = split_words(inner)
    if not words:
        return inner
    ws = [w[3] for w in words]
    if bot_index:
        # Owner-approved split: "Grok Bot templates," white, "plugins & skills" gradient.
        start = next((k for k, w in enumerate(ws) if w == "plugins"), None)
        if start is None:
            start = choose_start(ws)
    else:
        start = choose_start(ws)
    if start is None or start >= len(words):
        return inner
    sel = words[start:]
    # A phrase that crosses inline tags (e.g. <code>) gets one wrapper when only simple inline tags sit inside.
    i0, a0 = sel[0][0], sel[0][1]
    i1, b1 = sel[-1][0], sel[-1][2]
    if i1 != i0:
        off0 = sum(len(t) for t in tokens[:i0]) + a0
        off1 = sum(len(t) for t in tokens[:i1]) + b1
        mid = inner[off0:off1]
        if not re.search(r"<(?!/?(?:code|em|strong|b|i|span)\b)[^>]*>", mid) and 'bt-count' not in mid:
            return inner[:off0] + HL_OPEN + mid + "</span>" + inner[off1:]
    # keep trailing whitespace outside the span
    by_tok = {}
    for i, a, b, _ in sel:
        if i in by_tok:
            by_tok[i] = (by_tok[i][0], b)
        else:
            by_tok[i] = (a, b)
    for i, (a, b) in by_tok.items():
        tok = tokens[i]
        tokens[i] = tok[:a] + HL_OPEN + tok[a:b] + "</span>" + tok[b:]
    return "".join(tokens)


def fix_bot_index_css(s):
    s = s.replace(".bt-h1{color:#e5484d;display:flex;", ".bt-h1{display:flex;")
    s = s.replace("[data-theme=dark] .bt-h1{color:#e5484d}[data-theme=light] .bt-h1{color:#ce2c31}", "")
    s = s.replace(".bt-h1-flame{width:.85em;height:.85em;flex:0 0 .85em}", "")
    return s


def transform(rel, s):
    rel = rel.replace(os.sep, "/")
    if rel == "index.html" or "<h1" not in s:
        return s
    if not re.search(r"<link\b[^>]*href=[\"'][^\"']*styles\.css", s):
        return s
    bot_index = rel == "bot-templates/index.html"
    if bot_index:
        s = fix_bot_index_css(s)
    # only the first h1 in the body is the main title
    body = s.find("<body")
    head, rest = (s[:body], s[body:]) if body >= 0 else ("", s)
    m = H1.search(rest)
    if not m:
        return s
    new_inner = heading(m.group(2), bot_index)
    rest = rest[:m.start(2)] + new_inner + rest[m.end(2):]
    return head + rest


ONE_WORD_CONVERTED = 0


def _one_word_title(inner):
    tokens, words = split_words(_strip_hl(FLAME.sub("", inner)))
    return bool(words) and len(words) == 1


def run(root="."):
    global ONE_WORD_CONVERTED
    changed = 0
    ONE_WORD_CONVERTED = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for name in files:
            if not name.endswith(".html"):
                continue
            full = os.path.join(base, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            with open(full, encoding="utf-8", newline="") as fh:
                s = fh.read()
            t = transform(rel, s)
            if t != s:
                body = s.find("<body")
                rest = s[body:] if body >= 0 else s
                m = H1.search(rest)
                if m and _one_word_title(m.group(2)) and 'class="hl"' not in m.group(2):
                    ONE_WORD_CONVERTED += 1
                with open(full, "w", encoding="utf-8", newline="") as fh:
                    fh.write(t)
                changed += 1
    print(f"page titles: homepage-style titles applied on {changed} pages")
    print(f"page titles: one-word titles converted {ONE_WORD_CONVERTED}")
    return changed


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else ".")
