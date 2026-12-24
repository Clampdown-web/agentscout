"""TASK-65: sponsor rails config -> sponsor.html #rail-slots section.

The rails themselves are rendered sitewide by app.js from
data/sponsor_rail.json (7,582 pages load app.js; regenerating every page
to bake the rails in would churn the whole site for a 46px strip).
This script owns the static half: it validates the config and rewrites
the marked #rail-slots section in the hand-written sponsor.html.
Idempotent; safe to run on every build.
"""
import html
import json
import os
import re

CONFIG = "data/sponsor_rail.json"
PAGE = "sponsor.html"
START = "<!--rail-slots:start-->"
END = "<!--rail-slots:end-->"
ANCHOR = "    <h2>Questions</h2>"


def load():
    cfg = json.load(open(CONFIG))
    slots = cfg.get("slots") or []
    ids = [s.get("id") for s in slots]
    if ids != ["T1", "T2", "T3", "B1", "B2", "B3"]:
        raise SystemExit(f"sponsor_rail.json: expected slots T1-T3,B1-B3, got {ids}")
    for s in slots:
        want = "top" if s["id"].startswith("T") else "bottom"
        if s.get("rail") != want:
            raise SystemExit(f"sponsor_rail.json: {s['id']} rail must be {want}")
        if s.get("name"):
            if not (s.get("url") or "").startswith("https://"):
                raise SystemExit(f"sponsor_rail.json: {s['id']} taken but url is not https")
            if not os.path.exists(s.get("logo") or ""):
                raise SystemExit(f"sponsor_rail.json: {s['id']} logo missing: {s.get('logo')}")
    if cfg.get("price_usd") != 150 or cfg.get("billing") != "month":
        raise SystemExit("sponsor_rail.json: price must stay 150/month unless the owner changes it")
    return cfg


def slot_card(cfg, s):
    price = cfg["price_usd"]
    rail_label = "Top Rail" if s["rail"] == "top" else "Bottom Rail"
    if s.get("name"):
        return (
            f'<article class="rail-slot taken"><p class="rail-slot-id">{s["id"]} · {rail_label}</p>'
            f'<p class="rail-slot-name"><img src="{html.escape(s["logo"])}" alt="" width="20" height="20">'
            f'{html.escape(s["name"])}</p>'
            f'<p class="rail-slot-state"><span class="pill">Taken</span></p></article>'
        )
    checkout = (cfg.get("stripe_checkout_url") or "").strip()
    if checkout:
        href = checkout + ("&" if "?" in checkout else "?") + f"client_reference_id=rail-{s['id'].lower()}"
    else:
        href = (
            "mailto:support@agentscouthq.com?subject="
            f"Sponsor%20Rail%20Slot%20{s['id']}%20(%24{price}%2Fmonth)"
        )
    return (
        f'<article class="rail-slot open"><p class="rail-slot-id">{s["id"]} · {rail_label}</p>'
        f'<p class="rail-slot-name">${price}/month</p>'
        f'<p class="rail-slot-state"><a class="btn primary" href="{html.escape(href, quote=True)}">Take this slot</a></p></article>'
    )


def section_html(cfg):
    price = cfg["price_usd"]
    cards = "\n      ".join(slot_card(cfg, s) for s in cfg["slots"])
    return f"""{START}
    <h2 id="rail-slots">Sponsor Rail Slots — ${price}/month</h2>
    <p class="note">Six fixed slots in the scrolling sponsor rails at the top and bottom of every page: three on the top rail (T1–T3), three on the bottom rail (B1–B3). Each slot shows your logo and name, clearly marked as sponsored, and links to your site. Sponsorship never changes rankings or review scores.</p>
    <div class="rail-slots">
      {cards}
    </div>
    <ol class="rail-steps">
      <li>Pick an open slot above and check out (or email us with the slot ID until the checkout link is live).</li>
      <li>Send your product name, link, and logo to support@agentscouthq.com.</li>
      <li>We add you to the rail config and your slot goes live on the next site build.</li>
    </ol>
{END}
"""


def refresh():
    cfg = load()
    page = open(PAGE).read()
    block = section_html(cfg)
    if START in page and END in page:
        page = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", block, page, flags=re.S)
    elif ANCHOR in page:
        page = page.replace(ANCHOR, block + "\n" + ANCHOR, 1)
    else:
        raise SystemExit("sponsor.html: rail-slots markers and Questions anchor both missing")
    open(PAGE, "w").write(page)
    taken = [s["id"] for s in cfg["slots"] if s.get("name")]
    print(f"sponsor rail slots refreshed: taken={taken or 'none'}")
    return cfg


if __name__ == "__main__":
    refresh()
