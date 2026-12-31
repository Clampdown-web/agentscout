"""Homepage Side Spots: data/side_spots.json -> submit.html #tier-sidespot.

Mirrors build_sponsor_rail.py. Two slots, S1 and S2. A taken slot (name filled)
shows a Taken pill. An open slot shows its own Buy button, which sends the
buyer to the submit form and then to that slot's checkout link.
"""
import html
import json
import os
import re

CONFIG = "data/side_spots.json"
PAGE = "submit.html"
START = "<!--side-spots:start-->"
END = "<!--side-spots:end-->"
ANCHOR = "<!--rail-slots:end-->"

SIDE_CSS = """    #tier-sidespot{scroll-margin-top:120px;margin-top:28px}
    .side-slots{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:16px 0}
    @media(max-width:900px){.side-slots{grid-template-columns:1fr}}
    .side-slot{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:8px 16px;min-width:0}
    .side-slot.open{grid-template-areas:"main badge" "main points"}
    .side-slot.open .side-slot-main{grid-area:main}
    .side-slot.open .side-slot-badge{grid-area:badge}
    .side-slot.open .side-slot-points{grid-area:points}
    @media(max-width:1099px){
      .side-slot.open{display:flex;flex-direction:column;gap:10px}
      .side-slot-points{width:100%}
    }
    .side-slot-id{margin:0;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
    .side-slot-price{margin:0;font-size:22px;font-weight:800;color:var(--text)}
    .side-slot-terms{margin:0;color:var(--muted);font-size:13px}
    .side-slot-name{margin:0;display:flex;align-items:center;gap:8px;font-weight:700;color:var(--text)}
    .side-slot-name img{width:20px;height:20px;border-radius:4px}
    .side-slot-state{margin:4px 0 0}
    .side-slot-badge{display:inline-block;font-size:11px;font-weight:800;letter-spacing:.05em;color:#0369a1;border:1px solid #0ea5e9;border-radius:999px;padding:2px 8px;margin:0 0 8px}
    html[data-theme=dark] .side-slot-badge{color:#7dd3fc}
    .side-slot-points{margin:0;padding-left:16px;color:var(--muted);font-size:13px;line-height:1.5}
    .side-slot-note{margin:12px 0 0;color:var(--muted);font-size:13.5px;line-height:1.45}
    #side-details{margin:0 0 16px;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--card)}
    #side-details[hidden]{display:none}
"""

SUBMIT_LAYOUT_CSS = """    @media(max-width:640px){.pkg-grid{margin-right:0}}
    @media(min-width:641px) and (max-width:1440px){
      html body:not(:has(.lb-board)) main.wrap,html body:not(:has(.lb-board)) footer.footcols .wrap{padding-left:24px!important;padding-right:24px!important}
    }
    @media(min-width:641px) and (max-height:520px){
      html body:not(:has(.lb-board)) main.wrap,html body:not(:has(.lb-board)) footer.footcols .wrap{padding-left:24px!important;padding-right:24px!important}
    }
    .scrollbtns{display:none}
    .pkg-grid{align-items:stretch}
    .pkg-card{height:100%}
"""


def load():
    cfg = json.load(open(CONFIG, encoding="utf-8"))
    slots = cfg.get("slots") or []
    ids = [s.get("id") for s in slots]
    if ids != ["S1", "S2"]:
        raise SystemExit(f"side_spots.json: expected slots S1,S2, got {ids}")
    if cfg.get("price_usd") != 59 or cfg.get("billing") != "month":
        raise SystemExit("side_spots.json: price must stay 59/month unless the owner changes it")
    seen = {}
    for s in slots:
        checkout = (s.get("checkout_url") or "").strip()
        if not checkout.startswith("https://buy.stripe.com/"):
            raise SystemExit(f"side_spots.json: {s['id']} checkout_url must be a https://buy.stripe.com/ link")
        if checkout in seen:
            raise SystemExit(f"side_spots.json: {s['id']} and {seen[checkout]} share one checkout link")
        seen[checkout] = s["id"]
        if s.get("name"):
            if not (s.get("url") or "").startswith("https://"):
                raise SystemExit(f"side_spots.json: {s['id']} taken but url is not https")
            if not os.path.exists(s.get("logo") or ""):
                raise SystemExit(f"side_spots.json: {s['id']} logo missing: {s.get('logo')}")
    return cfg


def checkout_for(cfg, slot):
    return (slot.get("checkout_url") or "").strip()


def audience_figures():
    """Same saved Cloudflare figures the homepage Live Audience panel prints."""
    import build_sponsor_stats as stats
    state = stats._read(stats.STATE)
    visits = state.get("visits") or {}
    followers = state.get("followers") or {}
    avg = stats._pos(visits.get("avg7"))
    visits_30 = stats.visits_30d(state)
    combined = stats._pos(followers.get("clampdown19")) + stats._pos(followers.get("agentscouthq"))
    if not (avg and visits_30 and combined):
        raise SystemExit("side spots: homepage audience figures are missing")
    return avg, visits_30, combined


def audience_sentence():
    avg, visits_30, combined = audience_figures()
    return (
        f"Site-wide traffic, from the same Cloudflare figures as the Live Audience panel: "
        f"about {avg:,} visits a day (7-day average), {visits_30:,} visits in the last 30 days, "
        f"and {combined:,} combined X followers."
    )


def slot_card(cfg, slot):
    price = cfg["price_usd"]
    checkout = checkout_for(cfg, slot)
    data = f' data-checkout-url="{html.escape(checkout, quote=True)}"'
    if slot.get("name"):
        logo = slot.get("logo") or ""
        img = f'<img src="{html.escape(logo)}" alt="" width="20" height="20">' if logo else ""
        return (
            f'<article class="side-slot taken"{data}><p class="side-slot-id">{html.escape(slot["id"])} · Side Spot</p>'
            f'<p class="side-slot-name">{img}{html.escape(slot["name"])}</p>'
            f'<p class="side-slot-state"><span class="pill">Taken</span></p></article>'
        )
    checkout_href = checkout + ("&" if "?" in checkout else "?") + f"client_reference_id=side-{slot['id'].lower()}"
    points = "".join(
        f"<li>{item}</li>"
        for item in (
            "Your logo, name, one-line pitch, and a Visit link to your site",
            "Homepage only: right column on desktop, under the top 10, pinned while the feed scrolls",
            "On a phone, the same card runs full width in the homepage feed",
            "One of only 2 Side Spots on the site",
            "Fast-Track included once: same-day review plus a 7-day Launch Boost",
            f"${price} a month, recurring. The spot stays yours while the subscription is active. Cancel anytime",
        )
    )
    return (
        f'<article class="side-slot open"{data}>'
        f'<p class="side-slot-badge">MONTHLY + FAST-TRACK</p>'
        f'<div class="side-slot-main"><p class="side-slot-id">{html.escape(slot["id"])} · SIDE SPOT</p>'
        f'<p class="side-slot-price">${price}/month</p>'
        f'<p class="side-slot-terms">Recurring · cancel anytime</p>'
        f'<p class="side-slot-state"><a class="btn primary" href="#free-form" '
        f'data-side-slot="{html.escape(slot["id"], quote=True)}" '
        f'data-checkout-href="{html.escape(checkout_href, quote=True)}">Buy</a></p></div>'
        f'<ul class="side-slot-points">{points}</ul></article>'
    )


def slot_options_html(cfg):
    parts = ['<option value="">Choose a slot</option>']
    for slot in cfg["slots"]:
        taken = bool(slot.get("name"))
        label = html.escape(slot["id"]) + (" (taken)" if taken else "")
        disabled = " disabled" if taken else ""
        parts.append(f'<option value="{html.escape(slot["id"], quote=True)}"{disabled}>{label}</option>')
    return "".join(parts)


def section_html(cfg):
    cards = "\n      ".join(slot_card(cfg, slot) for slot in cfg["slots"])
    preview = __import__("build_sponsor").placement_preview_btn("sidespot_59")
    price = cfg["price_usd"]
    return f"""{START}
    <div id="tier-sidespot">
    <h2 id="side-slots">Side Spot + Fast-Track <span class="hl">— ${price}/month</span></h2>
    <p class="note">Two homepage spots, S1 and S2. Your labeled card (logo, name, one-line pitch, Visit link) sits under the top 10 leaderboard on desktop and stays in view as visitors scroll; on a phone it runs full width in the feed. Not the same as the $39 Sponsor Rail, which is a strip on every page.</p>
    <p class="note">{audience_sentence()}</p>
    <p class="side-slot-note">Our rankings are never paid, and sponsored spots are always labeled.</p>
    {preview}
    <div class="side-slots">
      {cards}
    </div>
    </div>
{END}
"""


def refresh():
    cfg = load()
    page = open(PAGE, encoding="utf-8").read()
    if SIDE_CSS.strip() not in page and "</style>" in page:
        start = page.find("    #tier-sidespot{scroll-margin-top:120px;margin-top:28px}")
        end = page.find("    #side-details[hidden]{display:none}", start if start >= 0 else 0)
        if start >= 0 and end > start:
            end = page.find("\n", end)
            end = len(page) if end < 0 else end + 1
            page = page[:start] + page[end:]
        page = page.replace("</style>", SIDE_CSS + "</style>", 1)
    if SUBMIT_LAYOUT_CSS.strip() not in page and "</style>" in page:
        page = page.replace("</style>", SUBMIT_LAYOUT_CSS + "</style>", 1)
    block = section_html(cfg)
    if START in page and END in page:
        page = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", block, page, flags=re.S)
    elif ANCHOR in page:
        page = page.replace(ANCHOR, ANCHOR + "\n" + block, 1)
    elif 'id="tier-sidespot"' in page:
        page = re.sub(r'<!--sidespot:start-->.*?<!--sidespot:end-->', block, page, count=1, flags=re.S)
    else:
        raise SystemExit("submit.html: side spot markers and rail end marker both missing")
    if 'id="side_slot"' in page:
        opts = slot_options_html(cfg)
        page = re.sub(
            r'(<select id="side_slot"[^>]*>).*?(</select>)',
            lambda m: m.group(1) + opts + m.group(2),
            page,
            count=1,
            flags=re.S,
        )
    open(PAGE, "w", encoding="utf-8").write(page)
    taken = [s["id"] for s in cfg["slots"] if s.get("name")]
    print(f"side spots refreshed: taken={taken or 'none'}")
    return cfg


if __name__ == "__main__":
    refresh()
