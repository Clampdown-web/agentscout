"""Every page <title> keeps ' · AgentScout' (owner rule, Dec 1 2026; rollout approved Dec 2 2026).

When a title is over the length cap, the descriptive part is shortened first and the brand stays.
The brand is never the thing that gets dropped.

- brand_title(t, cap, name=None): return t with ' · AgentScout' at the end, shortening the descriptive part to fit.
- run(): final build pass. Adds the brand to every published page title that lacks it (og:title and
  twitter:title follow when they matched the old title). Meta descriptions, URLs and body copy are untouched.
- missing(): the build guard. run() raises SystemExit(1) if any published page title still lacks AgentScout.

Caps: tool pages, news and guides 65, every other page group 60 (Google shows about 60).
Exception: a listing's full product name always stays whole (scripts/lint_seo_terms.py), so a few tool titles with very long names run over 65 as 'Full Name · AgentScout'.
Run by hand from the repo root: python3 build_title_brand.py [--check]
"""
import glob, html, os, re, sys

BRAND = " · AgentScout"
NAME = "AgentScout"
CAP_TOOLS = 65
CAP_OTHER = 60
SKIP_DIRS = {"data", "preview", "pagefind", "node_modules", "docs", "reports", ".git", "notes"}
STOP = {"a", "an", "the", "at", "to", "and", "of", "for", "with", "in", "on", "into", "by", "or", "your",
        "from", "before", "after", "as", "is", "are", "vs", "plus", "so", "but", "&", "—", "–", "-", "+",
        "em", "de", "e", "y", "la", "el", "do", "da", "para", "con", "en", "von", "und", "für", "du", "des", "les"}
_BREAKS = (": ", " — ", " – ", " (", ", ", " for ", " and ", " with ", " before ", " plus ", " so ", " as ", " without ", " after ")


def has_brand(t):
    return NAME in (t or "")


def _clean(x):
    return re.sub(r"\s+", " ", x or "").strip(" -–—:;,·|")


def _strip_brand_suffix(t):
    return re.sub(r"\s*(?:·|\||-|–|—)\s*AgentScout$", "", t).strip()


def _fits(base, cap):
    return len(base) + len(BRAND) <= cap


def _drop_tail_stops(words):
    while len(words) > 2 and (words[-1].lower().strip(",;:") in STOP or re.fullmatch(r"\d+\+?", words[-1])):
        words.pop()
    return words


def _word_cut(base, room, ellipsis=False):
    """Cut at a word boundary so that the result fits in `room` characters."""
    room_text = room - (1 if ellipsis else 0)
    if len(base) <= room_text:
        return base
    cut = base[:room_text] if base[room_text:room_text + 1] == " " else base[:room_text].rsplit(" ", 1)[0]
    words = _drop_tail_stops(cut.split(" "))
    out = _clean(" ".join(words))
    return out + ("…" if ellipsis else "")


def _clause_prefixes(base, breaks=None):
    seen = []
    for sep in (breaks or _BREAKS):
        for m in re.finditer(re.escape(sep), base):
            p = _clean(base[:m.start()])
            if p and p not in seen:
                seen.append(p)
    return seen


def _steps(base):
    """Cumulative, meaning-preserving shortenings, most faithful first."""
    t = base
    yield t
    x = re.sub(r": Which [^?]*\?", " compared (2026)", t)
    if x != t:
        t = x; yield t
    for pat, rep in ((r":? \d+ (?:similar tools|picks|ranked|ready-made)$", ""),
                     (r": Free & Open-Source$", ""), (r": Top Competitors$", ""),
                     (r" & Competitors$", ""), (r": what it does, pricing and alternatives$", ": pricing and alternatives"),
                     (r": pricing and alternatives$", ": alternatives"), (r": alternatives$", ""),
                     (r"^(\d+ )Best ", r"Best "), (r" in 2026", ""), (r" \(2026(?:, [^)]*)?\)", ""),
                     (r"(: [A-Za-z0-9 .+-]*template) by [^:]+$", r"\1")):
        x = re.sub(pat, rep, t)
        if x != t:
            t = _clean(x); yield t


def brand_title(t, cap, name=None, ellipsis=False):
    """Return the title with the brand suffix, descriptive part shortened to fit `cap`."""
    base = _clean(_strip_brand_suffix(t)) if has_brand(t) else _clean(t)
    if has_brand(t) and base.endswith(NAME):
        return t
    base = base.rstrip("…").rstrip() if base.endswith("…") and ellipsis else base
    for cand in _steps(base):
        if _fits(cand, cap):
            return cand + BRAND
    last = cand
    # Clause-level cut, keeping the product name (text before the first ': ') whole.
    # News headlines only break at punctuation (a cut mid-sentence gets an ellipsis instead).
    fit = [p for p in _clause_prefixes(last, (": ", " — ", " – ", " (", ", ") if ellipsis else None) if _fits(p, cap)]
    if fit and not ellipsis:
        best = max(fit, key=len)
        # A clause break that throws away most of the description loses to a clean word-boundary cut.
        wc = _word_cut(last, cap - len(BRAND))
        if len(wc) - len(best) >= 10:
            return wc + BRAND
        return best + BRAND
    # The name on its own: the part before the first ': ' (or a listed shorter name form).
    head = _clean(last.split(": ", 1)[0])
    room = cap - len(BRAND)
    if fit:  # news headline: prefer a clause break when it is long enough to keep the story
        best = max(fit, key=len)
        if len(best) >= 35:
            return best + BRAND
    forms = []
    if name:
        for x in (name, re.sub(r"\s*\([^)]*\)", "", name), re.split(r" [—–-] |: ", name)[0]):
            x = _clean(x)
            if x and x not in forms: forms.append(x)
    for x in forms + [head]:
        if len(x) <= room and not ellipsis:
            return x + BRAND
    return _word_cut(last if ellipsis else (forms[-1] if forms else head), room, ellipsis=ellipsis) + BRAND


def _cap_for(f):
    return CAP_TOOLS if f.startswith(("tools/", "news/", "guides/")) else CAP_OTHER


def _files():
    out = []
    for f in sorted(glob.glob("**/*.html", recursive=True)):
        if f.split("/")[0] in SKIP_DIRS:
            continue
        out.append(f)
    return out


def _title(s):
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    return html.unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else None


def _h1(s):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    return _clean(html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))) if m else None


def _names():
    try:
        import json
        return {x["slug"]: x["name"] for x in json.load(open("tools.json", encoding="utf-8"))}
    except Exception:
        return {}


def set_title(s, old, new):
    v = html.escape(new, quote=True)
    s = re.sub(r"<title>.*?</title>", lambda m: f"<title>{v}</title>", s, count=1, flags=re.S)
    for attr, nm in (("property", "og:title"), ("name", "twitter:title")):
        rx = re.compile(rf'(<meta {attr}="{nm}" content=")([^"]*)(")')
        m = rx.search(s)
        if m and html.unescape(m.group(2)) == old:
            s = rx.sub(lambda mm: mm.group(1) + v + mm.group(3), s, count=1)
    return s


def missing():
    bad = []
    for f in _files():
        t = _title(open(f, encoding="utf-8", errors="ignore").read())
        if t is not None and not has_brand(t):
            bad.append(f"{f}: {t}")
    return bad


def run(check_only=False, verbose=False):
    names = _names(); changed = 0; log = []
    for f in _files():
        s = open(f, encoding="utf-8").read()
        t = _title(s)
        if t is None:
            continue
        slug = f[6:-5] if f.startswith("tools/") and f.endswith(".html") else None
        nm = names.get(slug) if slug else None
        branded_ok = has_brand(t) and (len(t) <= max(_cap_for(f), CAP_TOOLS) or not re.search(r"(?:·|\||-|–|—)\s*AgentScout$", t))
        # A short branded title can still have lost the catalog name when an earlier
        # trim cut at the first colon. Those pages are not done.
        name_missing = bool(nm) and nm.lower() not in html.unescape(t).lower()
        if branded_ok and not name_missing:
            continue  # branded and short enough, or the brand is at the front (kept as is)
        src = t
        ell = f.startswith("news/")
        if ell and t.endswith("…"):
            h = _h1(s)
            if h and h.startswith(t[:-1].rstrip()[:30]): src = h
        nm = names.get(slug) if slug else None
        new = brand_title(src, _cap_for(f), nm, ellipsis=ell)
        if nm and nm.lower() not in new.lower():
            # A prior trim can already have replaced the clause after the first colon
            # with "pricing and alternatives", so the incoming title no longer contains
            # the catalog name. The full product name stays in the title even when that
            # makes the title longer than the cap. The brand stays.
            new = nm + BRAND
        if new == t:
            continue
        if not check_only:
            open(f, "w", encoding="utf-8").write(set_title(s, t, new))
        changed += 1; log.append((f, t, new))
    if verbose:
        for f, a, b in log: print(f"{f} | {a} => {b}")
    print(f"title brand: {'would update' if check_only else 'updated'} {changed} page titles")
    if not check_only:
        bad = missing()
        if bad:
            print(f"BUILD FAILED: {len(bad)} page titles lack AgentScout (owner rule: every title keeps the brand)")
            for line in bad[:30]: print(" ", line)
            raise SystemExit(1)
    return log


if __name__ == "__main__":
    if "--check" in sys.argv:
        bad = missing()
        print(f"{len(bad)} page titles lack AgentScout")
        for line in bad[:30]: print(" ", line)
        raise SystemExit(1 if bad else 0)
    run(verbose="-v" in sys.argv)
