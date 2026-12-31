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
    @media(max-width:700px){.side-slots{grid-template-columns:1fr}}
    .side-slot{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:8px 16px;min-width:0}
    .side-slot-id{margin:0;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
    .side-slot-price{margin:0;font-size:22px;font-weight:800;color:var(--text)}
    .side-slot-terms{margin:0;color:var(--muted);font-size:13px}
    .side-slot-name{margin:0;display:flex;align-items:center;gap:8px;font-weight:700;color:var(--text)}
    .side-slot-name img{width:20px;height:20px;border-radius:4px}
    .side-slot-state{margin:4px 0 0}
    .side-slot-badge{display:inline-block;font-size:11px;font-weight:800;letter-spacing:.05em;color:#0ea5e9;border:1px solid #0ea5e9;border-radius:999px;padding:2px 8px;margin:0 0 8px}
    .side-slot-points{margin:0;padding-left:16px;color:var(--muted);font-size:13px;line-height:1.5}
    #side-details{margin:0 0 16px;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--card)}
    #side-details[hidden]{display:none}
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
            "Homepage right column on desktop",
            "Full-width card in the phone feed",
            "Fast-Track included once at signup",
            "Always labeled Sponsored",
        )
    )
    return (
        f'<article class="side-slot open"{data}>'
        f'<div><p class="side-slot-id">{html.escape(slot["id"])} · SIDE SPOT</p>'
        f'<p class="side-slot-price">${price}/month</p>'
        f'<p class="side-slot-terms">Recurring · cancel anytime</p>'
        f'<p class="side-slot-state"><a class="btn primary" href="#free-form" '
        f'data-side-slot="{html.escape(slot["id"], quote=True)}" '
        f'data-checkout-href="{html.escape(checkout_href, quote=True)}">Buy</a></p></div>'
        f'<div><p class="side-slot-badge">MONTHLY + FAST-TRACK</p>'
        f'<ul class="side-slot-points">{points}</ul></div></article>'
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
    return f"""{START}
    <div id="tier-sidespot">
    <h2 id="side-slots">Side Spot + Fast-Track — ${cfg["price_usd"]}/month</h2>
    <p class="note">Two homepage Side Spots, S1 and S2. Each is a labeled Sponsored card in the homepage right column on desktop and a full-width card in the phone feed. Fast-Track is included once at signup, then the slot renews at $59/month. Sponsorship never changes rankings.</p>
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
        page = page.replace("</style>", SIDE_CSS + "</style>", 1)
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
