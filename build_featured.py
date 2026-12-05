"""Featured listings -> pinned 'Featured' block on the homepage and category pages.
Data: featured.json (list). Each entry:
  {"slug":"tool-slug", "scope":["homepage","crypto"], "expires":"2026-12-31", "paid":false, "note":"optional"}
scope: "homepage" and/or category slugs (as in categories/<slug>.html). Omit scope = homepage + the tool's own category.
expires: optional ISO date (Pacific); the entry stops showing after that day. A paid Fast-Track keeps that full window.
paid: true makes outbound links rel="sponsored nofollow noopener noreferrer" and the label reads "Sponsored".
label: false hides that card's badge (no "Sponsored" and no "Featured"). Omit label and the badge stays.
If every entry shown on the page has label false, the "placements are labeled" note is left off.
reason: why it's featured: "badge_backlink" (maker shows our AgentScout badge or a link; check with scripts/check_badge.py),
"editorial" or "paid". Add/remove entries with scripts/feature_tool.py. Not shown on the page; kept for our records.
Homepage: one bold card (latest "since"), then a compact row of up to 4 more. Anything past that
is listed under "See all Fast-Tracks" (#fast-tracks) in the same block. The block stays at the top of the
tool list, under the hero and the sitewide sponsor banner. It does not move or resize that banner or the stats bar.
With no active entries for a page, the block (and its markers) is removed entirely: no empty box.
One active homepage entry renders only the bold card.
Run after the other generators (idempotent). FEATURED_JSON overrides the data path for a local fixture.
"""
import json,os,re,glob,html,datetime
from zoneinfo import ZoneInfo
import build_extras
e=html.escape; S,E="<!--FEAT-START-->","<!--FEAT-END-->"
ROW=4  # compact cards in the row under the bold card; the rest go to See all Fast-Tracks
def today(): return datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
def load():
    path=os.environ.get("FEATURED_JSON") or "featured.json"
    try: f=json.load(open(path))
    except Exception: return []
    T={x["slug"]:x for x in json.load(open("tools.json"))}; out=[]
    for f_ in f if isinstance(f,list) else []:
        x=T.get(f_.get("slug"))
        if not x or (f_.get("expires") and f_["expires"]<today()): continue
        sc=f_.get("scope") or ["homepage",build_extras.catslug(x["category"])]
        out.append((x,f_,set(sc)))
    return out
def _ord(items):
    # Latest since first. A missing since sorts last. Slug breaks a same-day tie.
    return sorted(items, key=lambda a: ((a[1].get("since") or ""), a[0].get("slug") or ""), reverse=True)
def _lab(f):
    # label:false is an opt-out for a sample card. A missing label keeps Sponsored or Featured.
    if f.get("label") is False: return ""
    return "Sponsored" if f.get("paid") else "Featured"
def _badge(f, cls):
    lab=_lab(f)
    return f'<span class="{cls}">{lab}</span>' if lab else ""
def _note(items):
    if items and all(f.get("label") is False for _,f,_ in items): return ""
    paid=any(f.get("paid") for _,f,_ in items)
    text="Sponsored and featured placements are labeled. They don't affect our listings or ratings." if paid else "Featured placements are labeled and don't affect our listings or ratings."
    return f'<p class="fnote">{text}</p>'
def card(x,f,d):
    paid=bool(f.get("paid"))
    rel="sponsored nofollow noopener noreferrer" if paid else "noopener noreferrer"; url=x.get("website") or x.get("url") or ""
    out=f'<a class="fvisit" href="{e(url)}" target="_blank" rel="{rel}">Visit site<span class="sr-only"> for {e(x["name"])} (opens in new tab)</span> ↗</a>' if url else ""
    href=f'{d}tools/{x["slug"]}.html'
    return (f'<li class="card fcard"><a class="stretch" href="{href}" aria-label="{e(x["name"])} on AgentScout"></a>'
            f'{_badge(f,"flabel")}<div class="ct">{build_extras.ico(x,d)}<div class="tn"><h3>{e(x["name"])}</h3>'
            f'<div class="badges"><span class="b cat">{e(x["category"])}</span><span class="b">{e(x["pricing"])}</span></div></div></div><p class="hook">{e(x["description"])}</p>{out}</li>')
# Compact row + the See all list. Injected with the block so a cached styles.css still lays them out.
# Dark neon matches the rest of the site: #0d1222 tray, #070a14 cards. The bold .fcard rules stay in styles.css.
STYLE=('''<style>
#featlist{max-width:100%;min-width:0;overflow-x:clip}
.frow{list-style:none;margin:12px 0 0;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;width:100%;max-width:100%;min-width:0}
.fmini{min-width:0;border:1px solid var(--line);border-radius:14px;background:var(--card);overflow:hidden}
.fmini-a{display:flex;align-items:flex-start;gap:10px;min-width:0;max-width:100%;padding:10px 12px;color:inherit;text-decoration:none}
.fmini-body{display:flex;flex-direction:column;gap:2px;min-width:0;flex:1 1 auto}
.fmini-top{display:flex;align-items:center;gap:6px;min-width:0;max-width:100%}
.fmini-name,.fall-name{font-weight:700;font-size:14px;line-height:1.25;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fbadge{flex:none;font-size:10px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;line-height:1.4;padding:2px 6px;border-radius:999px;background:#5B5BF7;color:#fff}
.fmini-blurb{display:block;min-width:0;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px;line-height:1.35;color:var(--muted)}
.fmore{margin:12px 0 0;font-size:14px}.fmore a{font-weight:700}
.fall{margin-top:14px;min-width:0;max-width:100%;scroll-margin-top:84px}
.fall-h{margin:0 0 8px;font-size:15px;font-weight:700}
.fall-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px;min-width:0;max-width:100%}
.fall-list a{display:flex;flex-wrap:wrap;align-items:center;gap:8px;min-width:0;max-width:100%;box-sizing:border-box;padding:8px 10px;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;text-decoration:none}
.fall-list .fmini-blurb{flex:1 1 140px}
@media(max-width:900px){.frow{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:520px){.frow{grid-template-columns:minmax(0,1fr)}}
html[data-theme=dark] body.home #featlist.hsec{background:#0d1222;border-color:rgba(147,147,255,.5)}
html[data-theme=dark] .fmini,html[data-theme=dark] .fall-list a{background:#070a14;border-color:rgba(56,189,248,.4)}
</style>''')
def mini(x,f,d):
    href=f'{d}tools/{x["slug"]}.html'
    return (f'<li class="fmini"><a class="fmini-a" href="{href}">'
            f'{build_extras.ico(x,d)}<span class="fmini-body"><span class="fmini-top">'
            f'<span class="fmini-name">{e(x["name"])}</span>{_badge(f,"fbadge")}</span>'
            f'<span class="fmini-blurb">{e(x["description"])}</span></span></a></li>')
def all_list(items,d):
    lis="".join(
        f'<li><a href="{d}tools/{x["slug"]}.html">{build_extras.ico(x,d,"sm")}'
        f'<span class="fall-name">{e(x["name"])}</span>{_badge(f,"fbadge")}'
        f'<span class="fmini-blurb">{e(x["description"])}</span></a></li>'
        for x,f,_ in items)
    return (f'<div id="fast-tracks" class="fall" tabindex="-1">'
            f'<h3 class="fall-h">All active Fast-Tracks</h3><ul class="fall-list">{lis}</ul></div>')
def block(items,d):
    """Category pages keep one equal grid of the existing bold cards."""
    inner=(f'<h2 id="feat-h" class="feat-h">Featured</h2>'
           f'<ul class="fgrid">{"".join(card(x,f,d) for x,f,_ in items)}</ul>{_note(items)}')
    return f'{S}<section id="featlist" aria-labelledby="feat-h"><div class="wrap">{inner}</div></section>{E}'
def home_stack(home,d=""):
    """One bold card (latest since), then up to ROW compact cards. Past that, a See all anchor."""
    ordered=_ord(home)
    if not ordered: return ""
    lead,rest=ordered[0],ordered[1:1+ROW]
    row=f'<ul class="frow">{"".join(mini(x,f,d) for x,f,_ in rest)}</ul>' if rest else ""
    more=""
    if len(ordered)>1+ROW:
        more=f'<p class="fmore"><a href="#fast-tracks">See all Fast-Tracks</a></p>{all_list(ordered,d)}'
    x,f,_=lead
    inner=(f'{STYLE}<h2 id="feat-h" class="feat-h">Featured</h2>'
           f'<ul class="fgrid flead">{card(x,f,d)}</ul>{row}{more}{_note(ordered)}')
    return f'{S}<section id="featlist" class="hsec" aria-labelledby="feat-h">{inner}</section>{E}'
def put(path,html_,anchor,before=True):
    s=open(path).read(); s0=s
    s=re.sub(re.escape(S)+".*?"+re.escape(E),"",s,flags=re.S)
    if html_:
        i=s.find(anchor)
        if i<0: print("anchor missing",path); return
        if not before: i+=len(anchor)
        s=s[:i]+html_+s[i:]
    if s!=s0: open(path,"w").write(s)
def run():
    A=load()
    home=[a for a in A if "homepage" in a[2]]
    # Same anchor as before: top of the tool list, below the hero and the sitewide sponsor banner.
    put("index.html",home_stack(home,"") if home else "",'<section id="mcp-home"',before=True)
    for p in glob.glob("categories/*.html"):
        slug=os.path.basename(p)[:-5]
        if slug=="index": continue
        it=[a for a in A if slug in a[2]]
        # above the main category list (#cgrid), not a later related-tools grid
        put(p,block(it,"../").replace('<div class="wrap">','<div>',1) if it else "",'<div class="grid" id="cgrid')
    print("featured active:",len(A))
if __name__=="__main__": run()
