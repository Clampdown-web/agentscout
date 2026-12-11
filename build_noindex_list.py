"""Data-driven noindex list (owner-approved Dec 2, 2026: gentle cut, step B of the SEO traffic recovery plan).

data/noindex_list.json names pages that stay live and linked but are no longer offered to Google:
each one gets <meta name="robots" content="noindex,follow"> and leaves sitemap.xml (and sitemap-core.xml).
Canonicals, titles and page content are untouched. The list is the single source of truth, so a full
rebuild re-applies it. Idempotent.

  python3 build_noindex_list.py            apply to the committed pages and sitemap
  python3 build_noindex_list.py --check    report only, exit 1 if any listed page is still indexable or listed
  python3 build_noindex_list.py --revert   undo it: restore the pages and sitemap entries (using the lastmod
                                           saved in the list), then empty the list

The build does not call apply(). data/noindex_list.json stays empty, so a rebuild cannot
put those pages back to noindex. --revert undoes a list that is still filled.
"""
import json, os, re, sys

B = "https://agentscouthq.com/"
LIST = "data/noindex_list.json"
ROBOTS = '<meta name="robots" content="noindex,follow">'
ROBOTS_RE = re.compile(r'<meta name="robots" content="[^"]*">')
def _sitemap_files():
    """Every sitemap file that can list a URL: the index/sections plus core."""
    files = ["sitemap.xml", "sitemap-core.xml"]
    try:
        import build_extras as _X
        files += [n for n in _X.sitemap_section_files() if n not in files]
    except Exception:
        pass
    return [f for f in files if os.path.exists(f)]


def load(path=LIST):
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {"pages": []}
    return data if isinstance(data, dict) else {"pages": []}


def urls(path=LIST):
    """Full URLs on the list."""
    return [p["url"] for p in load(path).get("pages", []) if isinstance(p, dict) and str(p.get("url", "")).startswith(B)]


def file_for(url):
    p = url[len(B):] or "index.html"
    if p.endswith("/"):
        p += "index.html"
    return p


def _set_noindex(path):
    s = open(path, encoding="utf-8").read()
    if re.search(r'<meta name="robots" content="noindex[^"]*">', s):
        return False
    if ROBOTS_RE.search(s):
        s = ROBOTS_RE.sub(ROBOTS, s, count=1)
    else:
        s = s.replace("<head>", "<head>\n" + ROBOTS, 1)
    open(path, "w", encoding="utf-8").write(s)
    return True


def _drop_from_sitemap(path, drop):
    if not os.path.exists(path):
        return 0
    kept, skip, n = [], False, 0
    for line in open(path, encoding="utf-8").read().splitlines(True):
        if skip:
            if "</url>" in line:
                skip = False
            continue
        m = re.search(r"<loc>([^<]+)</loc>", line)
        if m and m.group(1) in drop:
            n += 1
            if "</url>" not in line:
                skip = True
            continue
        kept.append(line)
    if n:
        open(path, "w", encoding="utf-8").write("".join(kept))
    return n


def apply(path=LIST, quiet=False):
    items = urls(path)
    drop = set(items)
    changed = 0
    missing = []
    for u in items:
        f = file_for(u)
        if not os.path.isfile(f):
            missing.append(u)
            continue
        changed += _set_noindex(f)
    removed = sum(_drop_from_sitemap(sm, drop) for sm in _sitemap_files())
    if not quiet:
        print(f"noindex list: {len(items)} pages listed, {changed} newly set noindex,follow, "
              f"{removed} sitemap entries removed, {len(missing)} missing files")
    return {"listed": len(items), "newly_noindexed": changed, "sitemap_removed": removed, "missing": missing}


def check(path=LIST):
    """Problems: a listed page that is missing, still indexable, or still in a sitemap."""
    bad = []
    in_sm = set()
    for sm in _sitemap_files():
        in_sm |= set(re.findall(r"<loc>([^<]+)</loc>", open(sm, encoding="utf-8").read()))
    for u in urls(path):
        f = file_for(u)
        if not os.path.isfile(f):
            bad.append((u, "file missing")); continue
        if not re.search(r'<meta name="robots" content="noindex,follow">', open(f, encoding="utf-8").read()):
            bad.append((u, "not noindex,follow"))
        if u in in_sm:
            bad.append((u, "still in a sitemap"))
    return bad


def revert(path=LIST):
    data = load(path)
    items = [p for p in data.get("pages", []) if isinstance(p, dict)]
    import build_extras as _X
    added = 0
    for p in items:
        u = p["url"]; f = file_for(u)
        if os.path.isfile(f):
            s = open(f, encoding="utf-8").read()
            if p.get("group") == "bot-template":  # these shipped with an explicit index,follow
                s2 = ROBOTS_RE.sub('<meta name="robots" content="index,follow">', s, count=1)
            else:
                s2 = s.replace("<head>\n" + ROBOTS, "<head>", 1)
            if s2 != s:
                open(f, "w", encoding="utf-8").write(s2)
        if _X.sitemap_append_url(u, p.get("lastmod") or ""):
            added += 1
    if added and _X.sitemap_is_index():
        _X.split_sitemap_index()
    data["pages"] = []
    data["reverted"] = True
    json.dump(data, open(path, "w", encoding="utf-8"), indent=1)
    print(f"noindex list: reverted {len(items)} pages; sitemap entries re-added: {added}")


if __name__ == "__main__":
    if "--revert" in sys.argv:
        revert()
    elif "--check" in sys.argv:
        bad = check()
        for u, why in bad:
            print("PROBLEM", u, why)
        print(f"noindex list: {len(urls())} listed, {len(bad)} problems")
        sys.exit(1 if bad else 0)
    else:
        apply()
