"""Local pages for community, official, and open-source bot templates.

The /bot-templates/ index lists 195 rows. 56 already have a page on this site.
The other 139 only linked out. This writes one indexable page each, from the
name, description, category, and source page already on file (the x.ai text
fetched into source_desc, or the catalog description for the GitHub repos).

It does not invent features. It does not change the noindex list or the
thin-page rule. Pages start index,follow. build_noindex_list.apply() still
hides only the URLs on data/noindex_list.json.
"""
import datetime
import html
import json
import os
import re

import build_bot_templates as bt
from build_title_brand import brand_title

SITE = bt.SITE
D = bt.D
MARK = "<!-- btx-catalog -->"
CHECKED = "2026-12-02"
# Real marks found for these templates. Each file is a square PNG, at least 64px,
# at most 20KB, and it opened as an image. The credit is the line on the page.
# galleonlabs is a GitHub organization, so its avatar counts (scripts/add_tools.py).
REAL_LOGOS = {
    "oss-hypergrok-trading-desk": (
        "icons/gh-galleonlabs.png",
        "The picture is the galleonlabs organization mark on GitHub.",
    ),
    "oss-awesome-grokbot": (
        "icons/logo-oss-awesome-grokbot.png",
        "The picture is the awesome-grokbot favicon from the project site.",
    ),
    "cb-illo": (
        "icons/logo-cb-illo.png",
        "The picture is the illo skill mark from illo-skill.com.",
    ),
    "cb-dealer": (
        "icons/logo-cb-dealer.png",
        "The picture is the FAF mark from faf.one.",
    ),
    "cb-forge-template-foundry": (
        "icons/logo-cb-forge-template-foundry.png",
        "The picture is the God of Prompt mark from godofprompt.ai.",
    ),
    "cb-grok-bot-video-studio": (
        "icons/logo-cb-grok-bot-video-studio.png",
        "The picture is the SMF Works mark from smfworks.com.",
    ),
}
EMOJI = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")
HOW = re.compile(
    r"^(Never|Do not|Don't|If |On first|You approve|You sign|Ask |Type |Daily |Weekday|After |Before |Only )",
    re.I,
)


def esc(s):
    return html.escape(s or "", quote=True)


def clean(text):
    text = html.unescape(text or "")
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace(" \u2014 ", ": ").replace("\u2014", ": ").replace("\u2013", "-")
    text = EMOJI.sub("", text)
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip()


def sentences(text):
    out = []
    for line in clean(text).splitlines():
        line = line.strip(" -\t")
        if not line:
            continue
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", line)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if part[-1] not in ".!?":
                part += "."
            out.append(part)
    return out


def lead(name, desc):
    sents = [s for s in sentences(desc) if s.lower().strip(".!?") != name.lower()]
    if not sents:
        return name + "."
    first = sents[0]
    if first.lower().startswith(name.lower()):
        opened = first
    elif re.match(r"^(A|An)\s", first):
        opened = name + " is " + first[0].lower() + first[1:]
    elif re.match(r"^Open-source\b", first):
        opened = name + " is an " + first[0].lower() + first[1:]
    elif re.match(r"^[A-Z][a-z]+s\b", first):
        opened = name + " " + first[0].lower() + first[1:]
    else:
        opened = name + ": " + first[0].lower() + first[1:]
    if opened[-1] not in ".!?":
        opened += "."
    chosen = [opened]
    words = len(opened.split())
    for sent in sents[1:]:
        chosen.append(sent)
        words += len(sent.split())
        if words >= 70 or len(chosen) >= 4:
            break
    return " ".join(chosen)


def audience(sents):
    found = []
    for sent in sents:
        if re.search(r"\b[Ff]or\b", sent) and re.search(
            r"\b(teams?|founders?|sellers?|owners?|freelancers?|agencies|engineers?|designers?|students?|parents?|testers?|devs?|developers?|businesses|people|users|creators?|operators?|managers?|brand)\b",
            sent,
        ):
            found.append(sent)
    return found[:3]


def instructions(sents):
    found = []
    for sent in sents:
        if HOW.match(sent) or re.search(r"\b(asks to connect|without your|you approve|never sends|never deletes)\b", sent, re.I):
            found.append(sent)
    return found[:8]


def picture(rec):
    found = REAL_LOGOS.get(rec["id"])
    if found:
        path, credit = found
        if os.path.exists(f"{D}/{path}"):
            return path, f"{rec['name']} logo", credit
    path = rec["logo"]
    if not path or not os.path.exists(f"{D}/{path}"):
        return None, f"{rec['name']} icon", "No separate product logo was on the listing, so this page does not show one."
    if rec["kind"] == "oss" and rec["id"] not in REAL_LOGOS:
        return path, f"{rec['name']} creator photo", "The picture is the GitHub account photo, not a separate product logo."
    if rec["kind"] == "official" or rec.get("logo_src") == "x-share-image":
        return path, f"{rec['name']} icon", "The picture is the listing's shared icon, not a separate product logo."
    return path, f"{rec['name']} creator photo", "The picture is the creator's account photo, not a separate product logo."


def meta_desc(text):
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= 160:
        return text
    parts = re.split(r"(?<=[.!?])\s+", text)
    out = ""
    for part in parts:
        trial = (out + " " + part).strip()
        if len(trial) <= 160:
            out = trial
        else:
            break
    if out:
        return out
    return text[:157].rsplit(" ", 1)[0].rstrip(",;:")


def title_for(name, creator, kind):
    if kind == "oss":
        options = [f"{name} by {creator}", name]
    else:
        options = [f"{name}: Grok Bot template by {creator}", f"{name} by {creator}", name]
    for raw in options:
        titled = raw + " · AgentScout"
        if len(titled) <= 65:
            return titled
    return brand_title(name, 60)


def records():
    labels = json.load(open("data/bot-templates-cats.json", encoding="utf-8"))["_cats"]
    out = []
    for e in json.load(open("data/bot-templates-community.json", encoding="utf-8")):
        out.append({
            "id": e["id"], "kind": "community", "name": e["name"],
            "by": e.get("source_by") or e.get("handle") or "",
            "handle": (e.get("handle") or "").strip(),
            "url": e["url"], "desc": e.get("source_desc") or e["desc"], "short": e["desc"],
            "cats": [labels.get(k, k) for k in e.get("cats") or []],
            "cat_keys": e.get("cats") or [],
            "logo": "icons/" + e["logo"] if e.get("logo") else "",
            "logo_src": e.get("logo_src") or "",
            "badge": "Community", "platform": "Grok Bot",
            "checked": e.get("source_checked") or e.get("checked") or CHECKED,
            "acts": False, "cta": "Add on x.ai",
        })
    for e in json.load(open("data/bot-templates-official.json", encoding="utf-8")):
        out.append({
            "id": e["id"], "kind": "official", "name": e["name"],
            "by": e.get("source_by") or e.get("creator") or "SpaceX",
            "handle": "", "url": e["url"], "desc": e.get("source_desc") or e["desc"], "short": e["desc"],
            "cats": [labels.get(k, k) for k in e.get("cats") or []],
            "cat_keys": e.get("cats") or [],
            "logo": "icons/" + e["logo"] if e.get("logo") else "",
            "logo_src": "use-case-icon", "badge": "Official", "platform": "Grok Bot",
            "checked": e.get("source_checked") or e.get("checked") or CHECKED,
            "acts": bool(e.get("acts")), "cta": "Add on x.ai",
        })
    for e in json.load(open("data/bot-templates-oss.json", encoding="utf-8")):
        owner = e["repo"].split("/")[0]
        lic = e.get("license") or ""
        out.append({
            "id": e["id"], "kind": "oss", "name": e["name"], "by": owner, "handle": owner,
            "url": "https://github.com/" + e["repo"], "repo": e["repo"],
            "desc": e["desc"], "short": e["desc"],
            "cats": [labels.get(k, k) for k in e.get("cats") or []],
            "cat_keys": e.get("cats") or [],
            "logo": f"icons/gh-{owner.lower()}.png", "logo_src": "github-avatar",
            "badge": "Open source", "platform": "Open source",
            "checked": CHECKED, "acts": False, "cta": "View on GitHub",
            "stars": e.get("stars"), "license": lic if lic and lic != "NOASSERTION" else "",
        })
    return out


def checked_h(iso):
    return datetime.date.fromisoformat(iso[:10]).strftime("%b %-d, %Y")


def related(rec, pool):
    same = [o for o in pool if o["id"] != rec["id"] and set(o["cat_keys"]) & set(rec["cat_keys"])]
    rest = [o for o in pool if o["id"] != rec["id"] and o not in same]
    picked = (same + rest)[:4]
    return [(o["id"], o["name"], o["by"]) for o in picked]


def panels(rec, sents):
    blocks = []
    shown = sents[:12]
    items = "".join(f"<li>{esc(s)}</li>" for s in shown)
    extra = len(sents) - len(shown)
    if extra > 0:
        items += f"<li>{extra} more sentences are on the original listing.</li>"
    blocks.append(("Listing", "What the listing says", items))
    who = audience(sents)
    who_items = "".join(f"<li>{esc(s)}</li>" for s in who)
    filed = " and ".join(rec["cats"]) if rec["cats"] else "the bot templates index"
    who_items += f"<li>Filed on this directory under {esc(filed)}.</li>"
    blocks.append(("Who it's for", "Who it is for", who_items))
    how = instructions(sents)
    how_items = "".join(f"<li>{esc(s)}</li>" for s in how)
    if rec["acts"]:
        how_items += "<li>This directory marks the use case as acting with your approval.</li>"
    if rec["kind"] == "oss":
        bits = []
        if rec.get("stars") is not None:
            bits.append(f"{rec['stars']:,} GitHub stars in this directory's catalog")
        if rec.get("license"):
            bits.append(f"license {rec['license']}")
        tail = (", " + ", ".join(bits)) if bits else ""
        how_items += f"<li>The source is {esc(rec['repo'])} on GitHub{esc(tail)}. This page does not host the code.</li>"
    else:
        how_items += f"<li>Add {esc(rec['name'])} from its page on x.ai. This page links there and does not host the bot.</li>"
    blocks.append(("How to use it", "How to use it", how_items))
    if rec["kind"] == "oss":
        lic = f"<li>License on the catalog row: {esc(rec['license'])}.</li>" if rec.get("license") else "<li>The catalog row does not name a license.</li>"
        blocks.append(("Source", "Repository", lic))
    else:
        blocks.append(("Terms", "Terms that apply when you add it", bt.TERMS))
    return blocks


def hero_img(rec, alt):
    path, _alt, _note = picture(rec)
    if not path:
        letter = esc(rec["name"][:1].upper())
        return f'<span class="bt-ic big" aria-hidden="true">{letter}</span>'
    return f'<img class="bt-ic big logo" src="{esc(path)}" alt="{esc(alt)}" width="84" height="84" loading="lazy">'


def byline(rec):
    if rec["kind"] == "community" and rec["handle"]:
        who = esc(rec["by"])
        handle = f'<a href="https://x.com/{esc(rec["handle"])}" target="_blank" rel="noopener noreferrer">@{esc(rec["handle"])}</a>'
        if rec["by"] and rec["by"].lower() != rec["handle"].lower():
            return f"{who} ({handle})"
        return handle
    if rec["kind"] == "official":
        return f'{esc(rec["by"])} · <a href="https://x.ai/bot/use-cases" target="_blank" rel="noopener noreferrer">Official x.ai use case</a>'
    if rec["kind"] == "oss":
        return f'<a href="https://github.com/{esc(rec["handle"])}" target="_blank" rel="noopener noreferrer">@{esc(rec["handle"])}</a>'
    return esc(rec["by"])


def render(rec, shell, rel):
    sents = sentences(rec["desc"])
    prose = lead(rec["name"], rec["desc"])
    _path, alt, photo_note = picture(rec)
    title = title_for(rec["name"], rec["by"] or rec["name"], rec["kind"])
    # og/twitter titles in the 56 omit the brand suffix; the <title> keeps it.
    social = title[:-len(" · AgentScout")] if title.endswith(" · AgentScout") else title
    md = meta_desc(prose)
    url = f"{SITE}/{D}/{rec['id']}.html"
    page = shell
    page = re.sub(r'<meta name="robots" content="[^"]*">', '<meta name="robots" content="index,follow">', page, count=1)
    page = re.sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>", page, count=1, flags=re.S)
    page = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + esc(md), page, count=1)
    page = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m.group(1) + url, page, count=1)
    for key, val in (("og:title", social), ("og:description", md), ("og:url", url)):
        page = re.sub(rf'(<meta property="{key}" content=")[^"]*', lambda m, v=esc(val): m.group(1) + v, page, count=1)
    for key, val in (("twitter:title", social), ("twitter:description", md)):
        page = re.sub(rf'(<meta name="{key}" content=")[^"]*', lambda m, v=esc(val): m.group(1) + v, page, count=1)
    cw = bt.ld_script({
        "@context": "https://schema.org", "@type": "CreativeWork",
        "name": rec["name"], "description": clean(rec["short"]), "url": url,
        "sameAs": rec["url"], "author": {"@type": "Organization" if rec["kind"] != "community" else "Person", "name": rec["by"] or rec["name"]},
    })
    page = re.sub(r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "CreativeWork".*?</script>', lambda m: cw, page, count=1, flags=re.S)
    bc = bt.ld_script({
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "AgentScout", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "AI bot templates", "item": f"{SITE}/{D}/"},
            {"@type": "ListItem", "position": 3, "name": rec["name"], "item": url},
        ],
    })
    page = re.sub(r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "BreadcrumbList".*?</script>', lambda m: bc, page, count=1, flags=re.S)
    tabs = panels(rec, sents)
    tab_btns = "".join(
        f'<button type="button" role="tab" id="t-{i}" aria-controls="p-{i}" aria-selected="{"true" if i == 0 else "false"}" tabindex="{0 if i == 0 else -1}">{esc(t[0])}</button>'
        for i, t in enumerate(tabs)
    )
    tab_panels = "".join(
        f'<div class="bd-panel" role="tabpanel" id="p-{i}" aria-labelledby="t-{i}"{"" if i == 0 else " hidden"}><h2>{esc(t[1])}</h2><ul>{t[2]}</ul></div>'
        for i, t in enumerate(tabs)
    )
    share_e = {"slug": rec["id"], "name": rec["name"], "creator": rec["by"] or rec["name"], "desc": clean(rec["short"])}
    note = photo_note
    if note:
        note = " " + note
    if rec["kind"] == "oss":
        src = f'Taken from the {esc(rec["name"])} row in this directory and the GitHub repository. Item text is the catalog description.'
    else:
        src = f'Taken from the {esc(rec["name"])} page on x.ai. The listing text is quoted in the first tab.'
    rel_html = "".join(f'<li><a href="{a}.html">{esc(b)}</a> <span class="bt-by">by {esc(c)}</span></li>' for a, b, c in rel)
    logo_meta = path if (path := picture(rec)[0]) else ""
    main = (
        f'<main class="wrap bt" data-pagefind-body>{MARK}\n'
        f'<a class="bd-back" href="./">← Bot templates</a>\n'
        f'<div class="bd-top">{hero_img(rec, alt)}<div><h1 data-pagefind-weight="10">{esc(rec["name"])}</h1>'
        f'<div class="bd-meta"><span>by {byline(rec)}</span><span class="b">{esc(rec["badge"])}</span></div></div></div>\n'
        f'<p class="bd-long">{esc(prose)}</p>\n'
        f'<div class="bd-cta"><a class="btn primary" href="{esc(rec["url"])}" target="_blank" rel="noopener noreferrer">{esc(rec["cta"])} ↗</a>'
        f'<span class="sharewrap">{bt.share(share_e, "btn sharebtn", "Share this page", "Share")}<span class="sharecount" hidden></span></span></div>\n'
        f'<div class="bd-tabs" role="tablist" aria-label="{esc(rec["name"])} details">{tab_btns}</div>\n'
        f'{tab_panels}\n'
        f'<p class="bd-src">{src}</p>\n'
        f'<section class="bd-rel"><h2 class="bt-h">More Grok Bot templates</h2><ul>{rel_html}</ul></section>\n'
        f'<p class="bt-disc">AgentScout links to the original public listings and doesn\'t host copies. We aren\'t affiliated with xAI, Anthropic, OpenAI, OpenClaw, Cursor, n8n or the creators listed. Names and logos belong to their owners.{esc(note)} Listing checked {esc(checked_h(rec["checked"]))}.</p>\n'
        f'<span id="pfm" hidden><span data-pagefind-filter="type:Guides & best-of"></span>'
        + (f'<span data-pagefind-meta="logo:/{D}/{esc(logo_meta)}"></span>' if logo_meta else "")
        + f'<span data-pagefind-sort="date:{esc(rec["checked"][:10])}"></span><span data-pagefind-meta="type:Guides & best-of"></span></span></main>'
    )
    start = page.find("<main")
    end = page.find("</main>")
    if start < 0 or end < 0:
        raise SystemExit(f"shell has no main for {rec['id']}")
    return page[:start] + main + page[end + 7:]


def patch_index(recs):
    path = f"{D}/index.html"
    s = open(path, encoding="utf-8").read()
    for rec in recs:
        local = f'{rec["id"]}.html'
        name = f'<a href="{esc(rec["url"])}" target="_blank" rel="noopener noreferrer"><b>'
        repl = f'<a href="{local}"><b>'
        if name not in s:
            # Already local, or the URL was escaped differently.
            if f'<a href="{local}"><b>' not in s:
                raise SystemExit(f"index name link missing for {rec['id']}")
        else:
            s = s.replace(name, repl, 1)
        s = s.replace(f'"url": "{rec["url"]}"', f'"url": "{SITE}/{D}/{local}"')
        found = REAL_LOGOS.get(rec["id"])
        if found:
            pat = rf'(id="{re.escape(rec["id"])}"[^>]*><img class="bt-ic logo" src=")[^"]+(" alt=")[^"]+'
            s2, n = re.subn(pat, rf'\1{found[0]}\2{esc(rec["name"])} logo', s, count=1)
            if n != 1:
                raise SystemExit(f"index image missing for {rec['id']}")
            s = s2
    s = s.replace(
        "AgentScout hosts the index and the short description. The Add button opens the publisher's own listing, repo, or marketplace.",
        f"AgentScout hosts a page for each of the {__import__('build_bot_templates').live_bot_template_count()} templates, plus this index. The Add button still opens the publisher's own listing, repo, or marketplace.",
    )
    s = s.replace(
        "Open the template page on this site if there is one, then use Add.",
        "Open the template page on this site, then use Add.",
    )
    open(path, "w", encoding="utf-8").write(s)


def patch_sitemap(recs):
    path = "sitemap-other.xml"  # sitemap split Dec 10 (#337); bot-template URLs live here
    sm = open(path, encoding="utf-8").read()
    have = set(re.findall(r"<loc>([^<]+)</loc>", sm))
    rows = []
    for rec in recs:
        url = f"{SITE}/{D}/{rec['id']}.html"
        if url in have:
            continue
        rows.append(f"  <url><loc>{url}</loc><lastmod>2026-12-17</lastmod></url>\n")
    if not rows:
        return 0
    sm = sm.replace("</urlset>", "".join(rows) + "</urlset>", 1)
    open(path, "w", encoding="utf-8").write(sm)
    return len(rows)


def patch_llms():
    path = "llms.txt"
    if not os.path.exists(path):
        return
    s = open(path, encoding="utf-8").read()
    s2 = re.sub(
        r"(https://agentscouthq.com/bot-templates/)#(cb-[A-Za-z0-9-]+)",
        r"\1\2.html",
        s,
    )
    if s2 != s:
        open(path, "w", encoding="utf-8").write(s2)


def logo_report(recs):
    missing = []
    for rec in recs:
        kind, _alt, note = picture(rec)
        if rec["id"] in REAL_LOGOS and kind:
            continue
        missing.append((rec["id"], rec["name"], rec["kind"], note))
    return missing


def write_all():
    shell = open(f"{D}/haggle-bot.html", encoding="utf-8").read()
    recs = records()
    by_kind = {}
    for rec in recs:
        by_kind.setdefault(rec["kind"], []).append(rec)
    n = 0
    thin = []
    for rec in recs:
        if not picture(rec)[0]:
            raise SystemExit(f"{rec['id']} has no image")
        pool = by_kind[rec["kind"]]
        html_out = render(rec, shell, related(rec, pool))
        if 'content="noindex' in html_out:
            raise SystemExit(f"{rec['id']} inherited noindex")
        words = len(re.sub(r"<[^>]+>", " ", html_out.split("<main", 1)[-1].split("</main>", 1)[0]).split())
        if words < 80:
            thin.append((rec["id"], words))
        open(f"{D}/{rec['id']}.html", "w", encoding="utf-8").write(html_out)
        n += 1
    patch_index(recs)
    added = patch_sitemap(recs)
    patch_llms()
    missing = logo_report(recs)
    print(f"catalog pages: {n} written, sitemap +{added}, no real product logo: {len(missing)}, thin: {len(thin)}")
    if thin:
        print("thin", thin[:12])
    return {"pages": n, "sitemap": added, "no_logo": missing, "thin": thin}


if __name__ == "__main__":
    write_all()
