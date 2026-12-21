"""Ahrefs Web Analytics tag for every public HTML page.

The snippet is the exact tag Ahrefs issued for agentscouthq.com:
<script src="https://analytics.ahrefs.com/analytics.js" data-key="2gidVjTCm6uEqYs8/OXvyg" async></script>

apply(html, path) inserts that tag once inside <head> and, when the page
already has a Content-Security-Policy meta tag, rewrites that tag to the
canonical policy in csp.py (script-src and connect-src include
https://analytics.ahrefs.com). Idempotent: a page that already has the
tag once is left alone, and extra copies inside <head> are collapsed to one.

Called from ga4.apply, so every generator that stamps page chrome keeps
the tag, and again from build_extras' atexit hook after redirects are
rewritten. Redirect stubs are public URLs and get the tag too.

Skipped: data/ (except data/detail.tpl is edited as the tool-page source),
scripts/, preview/, pagefind/, worker trees, bot-packages/, og.html (the
share-card renderer), email fragments, and *.js.html.
"""
import os
import re

TAG = '<script src="https://analytics.ahrefs.com/analytics.js" data-key="2gidVjTCm6uEqYs8/OXvyg" async></script>'
HOST = "https://analytics.ahrefs.com"

_SKIP_PREFIX = (
    "data/",
    "scripts/",
    ".github/",
    "pagefind/",
    "preview/",
    "node_modules/",
    "app/",
    ".git/",
    "cloudflare-api-worker/",
    "cloudflare-mcp-worker/",
    "cloudflare-image-worker-patches/",
    "bot-packages/",
)
_SKIP_NAME = {"og.html", "outreach-tracker.html", "stats.js.html", "free-tools-rest.html"}
_CLOSE = re.compile(r"</head\s*>", re.I)


def public_page(path, html):
    """True when this path is a public HTML document that should carry the tag."""
    p = str(path or "").replace("\\", "/").lstrip("./")
    if p == "data/detail.tpl":
        return "</head>" in html.lower() or "</head>" in html
    if not p.endswith(".html") or p.endswith(".js.html"):
        return False
    if p.startswith(_SKIP_PREFIX) or os.path.basename(p) in _SKIP_NAME:
        return False
    if ".." in p.split("/"):
        return False
    low = (html or "")[:2000].lower()
    if "<head" not in low and "<!doctype" not in low and "<html" not in low:
        return False
    return _CLOSE.search(html or "") is not None


def insert(html):
    """Put TAG once, immediately before </head>. Collapse duplicates in the head."""
    match = _CLOSE.search(html)
    if not match:
        return html
    head, rest = html[: match.start()], html[match.start() :]
    if "<head" not in head.lower():
        return html
    count = head.count(TAG)
    if count == 1 and html.count(TAG) == 1:
        return html
    if count:
        head = head.replace(TAG, "")
    return head + TAG + rest


def apply(html, path="x.html"):
    """Insert the tag and allow the Ahrefs host in an existing CSP meta. Idempotent."""
    if not public_page(path, html):
        return html
    html = insert(html)
    import csp

    if csp._CSP.search(html):
        html = csp.apply_csp(html, path)
    return html


def apply_all(root="."):
    n = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d
            for d in dirnames
            if d not in (".git", "node_modules", "app", "preview", "pagefind") and not d.startswith(".")
        ]
        for name in filenames:
            if not name.endswith(".html"):
                continue
            path = os.path.relpath(os.path.join(dirpath, name), root)
            try:
                with open(path, encoding="utf-8") as handle:
                    original = handle.read()
            except (OSError, UnicodeError):
                continue
            updated = apply(original, path)
            if updated != original:
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(updated)
                n += 1
    return n


def _head(html):
    match = _CLOSE.search(html)
    return html[: match.start()] if match else ""


def audit(root="."):
    """Check every public HTML file. Returns (checked, problems)."""
    from html.parser import HTMLParser

    class _Scan(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=False)
            self.in_head = 0
            self.found = 0
            self.outside = 0
            self.bad_attrs = 0

        def handle_starttag(self, tag, attrs):
            if tag == "head":
                self.in_head += 1
            if tag != "script":
                return
            ad = dict(attrs)
            if ad.get("src") != "https://analytics.ahrefs.com/analytics.js":
                return
            if self.in_head:
                self.found += 1
            else:
                self.outside += 1
            if ad.get("data-key") != "2gidVjTCm6uEqYs8/OXvyg":
                self.bad_attrs += 1
            if not any(k == "async" for k, _v in attrs):
                self.bad_attrs += 1

        def handle_endtag(self, tag):
            if tag == "head" and self.in_head:
                self.in_head -= 1

    problems = []
    checked = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d
            for d in dirnames
            if d not in (".git", "node_modules", "app", "preview", "pagefind") and not d.startswith(".")
        ]
        for name in filenames:
            if not name.endswith(".html"):
                continue
            path = os.path.relpath(os.path.join(dirpath, name), root)
            try:
                with open(path, encoding="utf-8") as handle:
                    html = handle.read()
            except (OSError, UnicodeError) as exc:
                problems.append(f"{path}: unreadable ({exc})")
                continue
            if not public_page(path, html):
                continue
            checked += 1
            head = _head(html)
            if head.count(TAG) != 1:
                problems.append(f"{path}: exact tag in <head> x{head.count(TAG)}")
            if html.count(TAG) != 1:
                problems.append(f"{path}: exact tag in file x{html.count(TAG)}")
            pos = head.find(TAG)
            if pos > 0 and head[:pos].rstrip()[-1:] != ">":
                problems.append(f"{path}: tag is not between tags")
            if 'http-equiv="Content-Security-Policy"' in html and HOST not in html:
                problems.append(f"{path}: CSP does not allow {HOST}")
            scan = _Scan()
            try:
                scan.feed(html)
                scan.close()
            except Exception as exc:
                problems.append(f"{path}: HTML parse failed ({exc})")
                continue
            if scan.found != 1 or scan.outside or scan.bad_attrs:
                problems.append(
                    f"{path}: parser saw head={scan.found} outside={scan.outside} bad_attrs={scan.bad_attrs}"
                )
    return checked, problems


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--check":
        checked, problems = audit()
        print(f"ahrefs: checked {checked} public HTML files, {len(problems)} problems")
        for line in problems[:40]:
            print(line)
        raise SystemExit(1 if problems else 0)
    print("ahrefs: updated", apply_all(), "pages")
