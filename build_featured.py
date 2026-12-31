"""Featured listings -> pinned paid-placement block on the homepage, Latest tools, and category pages.
Data: featured.json (list). Each entry:
  {"slug":"tool-slug", "scope":["homepage","crypto"], "expires":"2026-12-31", "paid":false, "note":"optional",
   "amount":15}
scope: "homepage", "new" (/new.html Latest tools), and/or category slugs (as in categories/<slug>.html).
  Omit scope: a paid Fast-Track under $49 uses "new" + the tool's own category; a $49 or $99 paid
  placement uses homepage + "new" + the tool's own category; unpaid editorial uses homepage + category.
  Homepage Featured is reserved for $49 and $99 paid placements.
expires: optional ISO date (Pacific); the entry stops showing after that day. A paid Fast-Track keeps that full window.
paid: true makes outbound links rel="sponsored nofollow noopener noreferrer" and the label reads "Sponsored".
amount: dollars paid for the placement. Generic, no hard-coded tier list: the homepage block sorts
  whatever paid placements exist by amount, highest first. A paid entry without an amount counts as $15
  (the Fast-Track default); an unpaid entry counts as $0. Set it with scripts/feature_tool.py add --amount=N.
featured_pitch: optional 2-line pitch for the big card (falls back to the tool description, clamped to 2 lines).
featured_facts: optional list of short fact chips for the big card (e.g. ["7 days free, no card", "then $5/mo"]).
label: false hides that card's badge (no "Sponsored" and no "Featured"). Omit label and the badge stays.
If every entry shown on the page has label false, the "placements are labeled" note is left off.
reason: why it's featured: "badge_backlink" (maker shows our AgentScout badge or a link; check with scripts/check_badge.py),
"editorial" or "paid". Add/remove entries with scripts/feature_tool.py. Not shown on the page; kept for our records.
Homepage: ONE block, paid placements only, highest price first. The sitewide sponsor
  (data/sponsor_bar.json, when SPONSOR_ENABLED is True in build_site.py and the record has
  name + pitch + url) renders as a full-width sponsor card in
  its price spot in the block (above the featured row when it paid at least as much as the top
  featured entry, below it when it paid less); the floating sponsor pill is removed from the
  homepage when that card renders (other pages keep the pill). Paid featured entries render as compact cards in one row (up to ROW),
  ordered by amount, then by latest "since". Anything past that is listed under "See all Fast-Tracks"
  (#fast-tracks) in the same block. With no paid placement and no sponsor, the block renders nothing.
  Category pages and /new.html use the same big cards: paid entries first,
  highest amount first, unpaid or editorial entries below in add order, newest first.
  Those pin boxes render a 3-column grid on desktop and a horizontal swipe row on mobile.
  /new.html places the 7-day pin box under the intro paragraph, above Submitted by makers.
  With no active entries for a page, that page renders no empty box.
Run after the other generators (idempotent). FEATURED_JSON overrides the data path for a local fixture.
"""
import json,os,re,glob,html,datetime
from zoneinfo import ZoneInfo
import build_extras
e=html.escape; S,E="<!--FEAT-START-->","<!--FEAT-END-->"
ROW=4  # compact cards in the row under the sponsor card; the rest go to See all Fast-Tracks
def today(): return datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
def load():
    path=os.environ.get("FEATURED_JSON") or "featured.json"
    try: f=json.load(open(path))
    except Exception: return []
    T={x["slug"]:x for x in json.load(open("tools.json"))}; out=[]
    for f_ in f if isinstance(f,list) else []:
        x=T.get(f_.get("slug"))
        if not x or (f_.get("expires") and f_["expires"]<today()): continue
        sc=f_.get("scope") or _default_scope(x,f_)
        out.append((x,f_,set(sc)))
    return out
def _amount(f):
    """Dollars paid for a featured entry. Generic: read from the entry, no hard-coded tier list.
    A paid entry without an amount is the $15 Fast-Track; an unpaid entry is $0."""
    try: a=int(f.get("amount") or 0)
    except (TypeError, ValueError): a=0
    if a: return a
    return 15 if f.get("paid") else 0
def _default_scope(x,f):
    """Omitted scope. $15 Fast-Track pins Latest tools + the tool's category.
    $49 / $99 paid placements also include Latest tools, because both tiers
    include everything in Fast-Track. Unpaid editorial keeps homepage + category."""
    cat=build_extras.catslug(x["category"])
    if f.get("paid") and _amount(f)<49: return ["new",cat]
    if f.get("paid") and _amount(f)>=49: return ["homepage","new",cat]
    return ["homepage",cat]
def _home_ok(f):
    """Homepage Featured Makers is reserved for $49 and $99 paid placements."""
    return bool(f.get("paid")) and _amount(f)>=49
def _new_ok(f,scope):
    """Latest tools pin: explicit "new" scope, a paid Fast-Track under $49,
    or a $49 / $99 paid placement (those tiers include Fast-Track)."""
    if "new" in scope: return True
    if not f.get("paid"): return False
    return True
def _ord(items):
    # Highest amount first, then latest since. A missing since sorts last. Slug breaks a same-day tie.
    return sorted(items, key=lambda a: (_amount(a[1]), (a[1].get("since") or ""), (a[0].get("slug") or "")), reverse=True)
def _sponsor_enabled():
    """Mirror of build_site.SPONSOR_ENABLED, read from source (no import: build_site.py runs
    the whole build at import time). Same pattern as build_prompts._asset_v(). Unreadable or
    unset means off, so the card stays hidden."""
    try:
        m=re.search(r'SPONSOR_ENABLED\s*=\s*(True|False)',open("build_site.py",encoding="utf-8").read())
    except Exception:
        return False
    return bool(m) and m.group(1)=="True"
def load_sponsor():
    """The active sitewide sponsor (data/sponsor_bar.json), or None when nothing is booked.
    Same readiness rule as build_sponsor.apply_bar: enabled AND name + pitch + url present.
    When SPONSOR_ENABLED is False in build_site.py the card stays hidden even if the record
    is complete."""
    if not _sponsor_enabled(): return None
    try: sp=json.load(open("data/sponsor_bar.json"))
    except Exception: return None
    if not isinstance(sp,dict) or not all(sp.get(k) for k in ("name","pitch","url")): return None
    return sp
def _spon_amount(sp):
    """Dollars paid for the sitewide sponsor. Generic: read from the record, no hard-coded tier list.
    A record without an amount is the $99 weekly rate."""
    try: a=int(sp.get("amount") or 0)
    except (TypeError, ValueError): a=0
    return a or 99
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
.frow-1,.frow-2,.frow-3{justify-content:center}
.frow-1{grid-template-columns:minmax(0,280px)}
.frow-2{grid-template-columns:repeat(2,minmax(0,280px))}
.frow-3{grid-template-columns:repeat(3,minmax(0,280px))}
.fmini{min-width:0;border:1px solid var(--line);border-radius:14px;background:var(--card);overflow:hidden}
.fmini-a{display:flex;align-items:flex-start;gap:10px;min-width:0;max-width:100%;min-height:44px;padding:10px 12px;color:inherit;text-decoration:none}
.fmini-body{display:flex;flex-direction:column;gap:2px;min-width:0;flex:1 1 auto}
.fmini-top{display:flex;align-items:center;gap:6px;min-width:0;max-width:100%}
.fmini-name,.fall-name{font-weight:700;font-size:14px;line-height:1.25;min-width:0;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;line-clamp:2;-webkit-box-orient:vertical}
.fbadge{flex:none;font-size:10px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;line-height:1.4;padding:2px 6px;border-radius:999px;background:#0284c7;color:#fff}
.fmini-blurb{display:block;min-width:0;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px;line-height:1.35;color:var(--muted)}
.fmore{margin:12px 0 0;font-size:14px}.fmore a{font-weight:700}
.fall{margin-top:14px;min-width:0;max-width:100%;scroll-margin-top:84px}
.fall-h{margin:0 0 8px;font-size:15px;font-weight:700}
.fall-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px;min-width:0;max-width:100%}
.fall-list a{display:flex;flex-wrap:wrap;align-items:center;gap:8px;min-width:0;max-width:100%;box-sizing:border-box;min-height:44px;padding:8px 10px;border-radius:12px;border:1px solid var(--line);background:var(--card);color:inherit;text-decoration:none}
.fall-list .fmini-blurb{flex:1 1 140px}
.spon{display:flex;align-items:center;gap:12px;min-width:0;max-width:100%;box-sizing:border-box;min-height:44px;padding:16px 18px;border:1px solid var(--line);border-radius:14px;background:var(--card);color:inherit;text-decoration:none}
.spon img{flex:none;width:48px;height:48px;border-radius:10px;object-fit:cover}
.spon-body{display:flex;flex-direction:column;gap:2px;min-width:0;flex:1 1 auto}
.spon-top{display:flex;align-items:center;gap:8px;min-width:0;max-width:100%}
.spon-name{font-weight:700;font-size:16px;line-height:1.3;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.spon-pitch{display:block;min-width:0;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px;line-height:1.4;color:var(--muted)}
@media(max-width:900px){.frow{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:520px){.frow{grid-template-columns:minmax(0,1fr)}.spon{padding:12px 14px}.spon img{width:40px;height:40px}.spon-name{font-size:14px}}
/* Size scales with price. Variants sit after the media queries so the ladder holds on mobile too. */
.fmini-lg .fmini-a{padding:12px 14px;min-height:48px}.fmini-lg .fmini-name{font-size:15px}
.spon-lg{padding:18px 20px}.spon-lg img{width:56px;height:56px}.spon-lg .spon-name{font-size:17px}
.spon-xl{padding:20px 22px}.spon-xl img{width:64px;height:64px}.spon-xl .spon-name{font-size:18px}
html[data-theme=dark] body.home #featlist.hsec{background:#0d1222;border-color:rgba(56,189,248,.5)}
html[data-theme=dark] .fmini,html[data-theme=dark] .fall-list a,html[data-theme=dark] .spon{background:#070a14;border-color:rgba(56,189,248,.4)}
/* Big Fast-Track card: 56px logo, full 2-line pitch, fact chips, two buttons. */
.frow{grid-template-columns:repeat(2,minmax(0,1fr))}
.frow-1{grid-template-columns:minmax(0,1fr)}
#makers-grid .fbig{grid-column:1/-1}
/* Owner Dec 19: single Featured card fills the full Featured box width at every viewport (portrait + landscape, phone/tablet/desktop); heading + disclaimer centered. Logo stays 56px. */
#featlist .feat-h{justify-content:center;text-align:center}#featlist .fnote{text-align:center}
.frow-2,.frow-3{grid-template-columns:repeat(2,minmax(0,1fr))}
.fbig{padding:16px 18px;display:flex;flex-direction:column;gap:10px;box-sizing:border-box}
.fbig .fmini-top{gap:12px}
.fbig .ico,.fbig .ico img{width:56px;height:56px;flex:none;border-radius:12px}
.fbig .ico,.fbig .ico img{background:transparent}
.fbig .fmini-name{font-size:18px}
.fpitch{margin:0;font-size:14.5px;line-height:1.45;color:var(--muted);overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;line-clamp:2;-webkit-box-orient:vertical}
.fpitch-full{overflow:visible;display:block;-webkit-line-clamp:none;line-clamp:none}
.fchips{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:6px}
.fchips li{font-size:12px;font-weight:600;line-height:1.35;padding:4px 10px;border-radius:999px;border:1px solid rgba(56,189,248,.45);color:var(--text)}
.fbtns{display:flex;gap:10px;margin-top:auto}
.fbtn{flex:1 1 0;display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:10px 14px;border-radius:10px;border:1px solid rgba(56,189,248,.55);font-weight:700;font-size:14px;text-decoration:none;color:var(--text);box-sizing:border-box}
.fbtn-main{background:#0284c7;border-color:#0284c7;color:#fff}
@media(max-width:700px){.frow,.frow-2,.frow-3{grid-template-columns:minmax(0,1fr)}}
@media(max-width:480px){.fbtns{flex-direction:column}.fbtn{width:100%;flex:none}.fbig{padding:14px}}
html[data-theme=dark] .fchips li{background:rgba(56,189,248,.14)}
/* Latest tools + category pin boxes: 3-col desktop grid, horizontal swipe on mobile. */
#featlist.feat-pin{max-width:100%;min-width:0;overflow-x:clip;contain:paint}
#featlist.feat-pin .frow,#featlist.feat-pin .frow-2,#featlist.feat-pin .frow-3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;justify-content:stretch}
#featlist.feat-pin .frow-1{grid-template-columns:minmax(0,1fr)}
#featlist.feat-pin .frow-2{grid-template-columns:repeat(2,minmax(0,1fr))}
@media(max-width:800px){
#featlist.feat-pin .frow,#featlist.feat-pin .frow-1,#featlist.feat-pin .frow-2,#featlist.feat-pin .frow-3{display:flex;flex-wrap:nowrap;overflow-x:auto;overflow-y:hidden;scroll-snap-type:x mandatory;-webkit-overflow-scrolling:touch;gap:12px;max-width:100%;padding:0 0 8px;scroll-padding-inline:0}
#featlist.feat-pin .fmini{flex:0 0 min(86%,320px);scroll-snap-align:start;max-width:320px}
}
</style>''')
def mini(x,f,d,tag="li"):
    # Big Fast-Track card (Dec 15 2026): 56px logo, name + Sponsored pill, full 2-line pitch
    # (featured_pitch, else the description clamped to 2 lines), fact chips from featured_facts,
    # and two buttons. No whole-card stretch link: the buttons are the links. Size still scales
    # with price: a $49 pin gets roomier padding than a $15 Fast-Track.
    big=_amount(f)>=49
    cls="fmini fbig fmini-lg" if big else "fmini fbig"
    href=f'{d}tools/{x["slug"]}.html'
    pitch=f.get("featured_pitch") or x.get("description") or ""
    facts=f.get("featured_facts") or []
    chips=('<ul class="fchips">'+ "".join(f"<li>{e(str(t))}</li>" for t in facts if str(t).strip()) +"</ul>") if facts else ""
    url=x.get("website") or x.get("url") or ""
    rel="sponsored noopener" if f.get("paid") else "noopener"
    visit=(f'<a class="fbtn" href="{e(url)}" target="_blank" rel="{rel}">Visit site'
           f'<span class="sr-only"> for {e(x["name"])} (opens in new tab)</span> \u2197</a>') if url else ""
    return (f'<{tag} class="{cls}"><span class="fmini-top">{build_extras.ico(x,d,"lg")}'
            f'<span class="fmini-name">{e(x["name"])}</span>{_badge(f,"fbadge")}</span>'
            f'<p class="fpitch{" fpitch-full" if f.get("featured_pitch") else ""}">{e(pitch)}</p>{chips}'
            f'<span class="fbtns"><a class="fbtn fbtn-main" href="{href}">See listing</a>{visit}</span></{tag}>')
def spon_card(sp,d=""):
    """The sitewide sponsor as a static card in the block: the pill's content (logo, name, pitch, link)
    in the same card language as the compact row, not fixed to the bottom of the screen. No close
    button: a placement is page content, not a dismissible overlay (and the pill's 24px button is
    below the 44px tap minimum). The whole card is the link, so the tap target is the full card.
    Size scales with price: the biggest card for the biggest payment, down to the base card."""
    amt=_spon_amount(sp)
    sz=" spon-xl" if amt>=499 else (" spon-lg" if amt>=349 else "")
    logo=f'<img src="{e(sp["logo"])}" alt="" width="48" height="48">' if sp.get("logo") else ""
    return (f'<a class="spon{sz}" href="{e(sp["url"])}" target="_blank" rel="sponsored nofollow noopener noreferrer" '
            f'aria-label="{e(sp["name"])} (sponsored, opens in new tab)">{logo}'
            f'<span class="spon-body"><span class="spon-top"><span class="spon-name">{e(sp["name"])}</span>'
            f'<span class="fbadge">Sponsored</span></span>'
            f'<span class="spon-pitch">{e(sp["pitch"])}</span></span></a>')
def all_list(items,d,heading="All active Fast-Tracks"):
    lis="".join(
        f'<li><a href="{d}tools/{x["slug"]}.html">{build_extras.ico(x,d,"sm")}'
        f'<span class="fall-name">{e(x["name"])}</span>{_badge(f,"fbadge")}'
        f'<span class="fmini-blurb">{e(x["description"])}</span></a></li>'
        for x,f,_ in items)
    return (f'<div id="fast-tracks" class="fall" tabindex="-1">'
            f'<h3 class="fall-h">{heading}</h3><ul class="fall-list">{lis}</ul></div>')
def _row(ordered,d,more_link="See all Fast-Tracks",more_heading="All active Fast-Tracks",pin=False):
    """Compact mini row (up to ROW) and the overflow list, as (row, more). Shared by the
    homepage block and the category block so both keep the same look: no bold card, card
    size scaling with price, every paid card labeled Sponsored. Pin pages (Latest tools
    and categories) show every active card in the 3-column / swipe row."""
    row_items=ordered if pin else ordered[:ROW]
    n=len(row_items)
    if pin:
        rcls="frow" if n>=3 or n==0 else f"frow frow-{n}"
    else:
        rcls="frow" if n>=4 or n==0 else f"frow frow-{n}"
    row=f'<ul class="{rcls}">{"".join(mini(x,f,d) for x,f,_ in row_items)}</ul>' if row_items else ""
    more=""
    if not pin and len(ordered)>ROW:
        more=f'<p class="fmore"><a href="#fast-tracks">{more_link}</a></p>{all_list(ordered,d,more_heading)}'
    return row,more
def _ordered(items):
    paid=_ord([a for a in items if a[1].get("paid")])
    unpaid=sorted([a for a in items if not a[1].get("paid")],
                  key=lambda a: ((a[1].get("since") or ""), (a[0].get("slug") or "")), reverse=True)
    return paid+unpaid
def block(items,d):
    """Category pages: paid entries first (highest amount first, the same rule as the
    homepage), unpaid or editorial entries below in add order, newest first. Same compact
    minis as the homepage — no bold cards. A $49 pin renders a slightly larger mini than
    a $15 Fast-Track, and every paid card is labeled Sponsored. Entries drop off after
    their end date (load()); with no active entries the block is not rendered (run())."""
    ordered=_ordered(items)
    row,more=_row(ordered,d,"See all featured","All featured tools",pin=True)
    inner=(f'{STYLE}<h2 id="feat-h" class="feat-h">Featured</h2>'
           f'{row}{more}{_note(items)}')
    return f'{S}<section id="featlist" class="feat-pin" aria-labelledby="feat-h"><div class="wrap">{inner}</div></section>{E}'
def new_block(items,d=""):
    """Latest tools (/new.html): 7-day Featured pin box. Same cards as category pages."""
    ordered=_ordered(items)
    row,more=_row(ordered,d,"See all featured","All featured tools",pin=True)
    inner=(f'{STYLE}<h2 id="feat-h" class="feat-h">Featured</h2>'
           f'{row}{more}{_note(items)}')
    return f'{S}<section id="featlist" class="feat-pin" aria-labelledby="feat-h">{inner}</section>{E}'
def home_stack(home,d="",sp=None):
    """Homepage block: paid placements only, highest amount first, card size scaling with price.
    The sitewide sponsor (when booked) is placed by its own amount against the featured entries:
    above the row when it paid at least as much as the top featured entry (the real case — the
    bar's weekly/monthly/bundle rates sit above the $49 pin, the most a featured entry can cost),
    below the row when it paid less. Featured entries among themselves are sorted by their own
    amount, highest first, and the $49 pin renders a slightly larger compact card than a smaller
    paid card. Homepage Featured is reserved for $49 and $99. Nothing renders
    when there is no paid placement and no sponsor."""
    ordered=_ord([a for a in home if _home_ok(a[1])])
    if not ordered and not sp: return ""
    row,more=_row(ordered,d)
    # Homepage v2 moves the booked $99 card under the Ask box. Keep it out of
    # this Featured block so the homepage never shows two $99 placements.
    if d == "" and os.path.exists("index.html") and "<!--HOME-SPONSOR-START-->" in open("index.html", encoding="utf-8").read():
        sp = None
    spon=spon_card(sp,d) if sp else ""
    # Price order across both kinds: the banner goes above the row when the sponsor paid at least
    # as much as the top featured entry, below it when it paid less.
    spon_first=not sp or not ordered or _spon_amount(sp)>=_amount(ordered[0][1])
    top=(spon+row) if spon_first else (row+spon)
    if ordered and all(f.get("label") is False for _,f,_ in ordered) and not sp: note=""
    elif ordered or sp: note='<p class="fnote">Sponsored and featured placements are labeled. They don\'t affect our listings or ratings.</p>'
    else: note=""
    inner=(f'{STYLE}<h2 id="feat-h" class="feat-h">Featured</h2>'
           f'{top}{more}{note}')
    return f'{S}<section id="featlist" class="hsec" aria-labelledby="feat-h">{inner}</section>{E}'
BAR_RX=re.compile(re.escape("<!--SPONSORBAR-START-->")+".*?"+re.escape("<!--SPONSORBAR-END-->"),re.S)
STALE_COMMENT="<!-- featured Fast-Track cards render here, at the top of the tool list, when featured.json has an active homepage entry -->"
def _drop_stale_comment(path):
    """The old marker comment before #mcp-home now points at the wrong place (the block moved
    above Services), so drop it. The FEAT-START/END markers identify the block."""
    s=open(path).read()
    if STALE_COMMENT in s: open(path,"w").write(s.replace(STALE_COMMENT,"",1))
def strip_bar(path):
    """Remove the floating sponsor pill from the homepage. It only runs when the sponsor card
    renders in the block, so the sponsor shows once, in the block, in price order. Other pages
    keep the pill (build_sponsor.apply_bar still injects it there). Same markers as apply_bar."""
    s=open(path).read(); s2=BAR_RX.sub("",s)
    if s2!=s: open(path,"w").write(s2)
def put(path,html_,anchor,before=True):
    s=open(path).read(); s0=s
    s=re.sub(re.escape(S)+".*?"+re.escape(E),"",s,flags=re.S)
    if html_:
        i=s.find(anchor)
        if i<0: print("anchor missing",path); return
        if not before: i+=len(anchor)
        s=s[:i]+html_+s[i:]
    if s!=s0: open(path,"w").write(s)
def pin_new(A):
    """new.html: 7-day Featured pin box under the intro paragraph, above Submitted by makers.
    Marker-wrapped, so re-runs replace the box instead of stacking. With no active Latest
    tools entries the box is omitted. Runs after build_recent regenerates new.html."""
    path="new.html"
    if not os.path.exists(path): return
    s=open(path).read(); s0=s
    # Drop leftover per-card makers-grid swaps from the previous pin style.
    s=re.sub(r'<!--FBIG:[^>]+-->.*?<!--/FBIG-->',"",s,flags=re.S)
    items=[a for a in A if _new_ok(a[1],a[2])]
    html_=new_block(items,"") if items else ""
    s=re.sub(re.escape(S)+".*?"+re.escape(E),"",s,flags=re.S)
    if html_:
        anchor='<h2 class="rgroup" id="makers"'
        i=s.find(anchor)
        if i<0:
            i=s.find('<h2 class="rgroup"')
        if i<0:
            print("anchor missing",path)
        else:
            s=s[:i]+html_+s[i:]
    if s!=s0: open(path,"w").write(s)
HOME_SPON_START = "<!--HOME-SPONSOR-START-->"
HOME_SPON_END = "<!--HOME-SPONSOR-END-->"


def place_home_sponsor(path="index.html"):
    """Move the existing homepage $99 sponsor card under the Ask box.

    Markup, data source, Sponsored label, and link behavior stay the spon_card()
    output. The invented unsold bar is removed. When no sponsor is booked the
    slot stays empty, which is the existing unsold behavior.
    """
    if not os.path.exists(path):
        return
    page = open(path, encoding="utf-8").read()
    page = re.sub(r'<div class="sitewide r3" id="sitewide-sponsor">.*?</div>', "", page, count=1, flags=re.S)
    # The old Featured block held this card above Services. Remove that copy
    # before writing the moved slot, so the homepage keeps exactly one.
    page = re.sub(
        r'<a class="spon[^"]*" href="[^"]*" target="_blank" rel="sponsored nofollow noopener noreferrer"[^>]*>.*?</a>',
        "",
        page,
        flags=re.S,
    )
    sp = load_sponsor()
    card = ('<div class="home-sponsor-slot">' + STYLE + spon_card(sp) + "</div>") if sp else ""
    slot = HOME_SPON_START + card + HOME_SPON_END
    if HOME_SPON_START in page and HOME_SPON_END in page:
        page = re.sub(re.escape(HOME_SPON_START) + r".*?" + re.escape(HOME_SPON_END), slot, page, count=1, flags=re.S)
    elif '<section id="new-today"' in page:
        page = page.replace('<section id="new-today"', slot + '<section id="new-today"', 1)
    open(path, "w", encoding="utf-8").write(page)
    if sp:
        strip_bar(path)
        page = open(path, encoding="utf-8").read()
        if HOME_SPON_START in page and card not in page:
            page = re.sub(re.escape(HOME_SPON_START) + r".*?" + re.escape(HOME_SPON_END), slot, page, count=1, flags=re.S)
            open(path, "w", encoding="utf-8").write(page)


def run():
    A=load()
    home=[a for a in A if "homepage" in a[2] and _home_ok(a[1])]
    sp=load_sponsor()
    paid_home=[a for a in home if a[1].get("paid")]
    # Directly under the hero, above Services: a buyer sees their paid placement within a
    # second or two of scrolling, never buried under Services or the tool list.
    # $49/$99 featured cards stay above Services. The booked $99 homepage card
    # itself is moved under the Ask box by place_home_sponsor().
    put("index.html",home_stack(home,"",None) if paid_home else "",'<section id="services"',before=True)
    place_home_sponsor()
    _drop_stale_comment("index.html")
    # Sitewide $99 bar sits under the header on other pages. The homepage keeps
    # exactly one $99 placement: the moved card under Ask.
    for p in glob.glob("categories/*.html"):
        slug=os.path.basename(p)[:-5]
        if slug=="index": continue
        it=[a for a in A if slug in a[2]]
        # above the main category list (#cgrid), not a later related-tools grid
        put(p,block(it,"../").replace('<div class="wrap">','<div>',1) if it else "",'<div class="grid" data-pg id="cgrid')
    pin_new(A)
    print("featured active:",len(A),"paid homepage:",len(paid_home),"sponsor:",bool(sp))
if __name__=="__main__": run()
