"""TASK-65: sponsor rails config -> submit.html #rail-slots section.

The rails themselves are rendered sitewide by app.js from
data/sponsor_rail.json (7,582 pages load app.js; regenerating every page
to bake the rails in would churn the whole site for a 46px strip).
This script owns the static half: it validates the config and rewrites
the marked #rail-slots section in the hand-written submit.html (TASK-66).
Idempotent; safe to run on every build.
"""
import html
import json
import os
import re

CONFIG = "data/sponsor_rail.json"
PAGE = "submit.html"
START = "<!--rail-slots:start-->"
END = "<!--rail-slots:end-->"
ANCHOR = '<h2 id="free-form"'


RAIL_CSS = """    #rail-slots{scroll-margin-top:62px;margin-top:36px}
    .rail-slots{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:16px 0}
    @media(max-width:700px){.rail-slots{grid-template-columns:1fr}}
    .rail-slot{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:8px 16px;min-width:0}
    .rail-slot-left{display:flex;flex-direction:column;gap:8px;min-width:0}
    .rail-slot-right{min-width:0}
    .rail-slot-price{margin:0;font-size:22px;font-weight:800;color:var(--text)}
    .rail-slot-terms{margin:0;color:var(--muted);font-size:13px}
    .rail-slot-badge{display:inline-block;font-size:11px;font-weight:800;letter-spacing:.05em;color:#6366f1;border:1px solid #6366f1;border-radius:999px;padding:2px 8px;margin:0 0 8px}
    .rail-slot-points{margin:0;padding-left:16px;color:var(--muted);font-size:13px;line-height:1.5}
    .rail-callout{background:rgba(99,102,241,.12);border:1px solid rgba(99,102,241,.45);border-radius:12px;padding:12px 14px;margin:14px 0;color:var(--text)}
    .rail-slot-id{margin:0;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
    .rail-slot-name{margin:0;display:flex;align-items:center;gap:8px;font-weight:700;color:var(--text);min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .rail-slot-name img{width:20px;height:20px;border-radius:4px;flex-shrink:0}
    .rail-slot-state{margin:auto 0 0}
    .rail-steps{color:var(--muted);margin:0 0 18px;padding-left:20px}
    .rail-steps li{margin:0 0 6px}
    .rail-signup h3,.rail-policy h3{font-size:clamp(19px,3vw,24px);margin:26px 0 8px;color:var(--text)}
    .rail-policy{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:4px 18px 14px;margin:18px 0;scroll-margin-top:62px}
    .rail-policy h4{font-size:17px;margin:20px 0 6px;color:var(--text)}
    .rail-policy ul,.rail-policy ol{padding-left:20px;margin:6px 0 10px}
    .rail-policy li{margin:0 0 6px}
    #free-form,#rail-details,.spkg-opt-rail{scroll-margin-top:120px}
    #rail-details{margin:0 0 16px;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--card)}
    #rail-details[hidden]{display:none}
    #rail-details h3{margin:0 0 8px;font-size:15px;color:var(--text)}
    .rail-policy code,.rail-signup code{font-size:.92em;color:var(--text)}
"""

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
    if cfg.get("price_usd") != 39 or cfg.get("billing") != "month":
        raise SystemExit("sponsor_rail.json: price must stay 39/month unless the owner changes it")
    top = (cfg.get("stripe_checkout_url") or "").strip()
    if top and not top.startswith("https://buy.stripe.com/"):
        raise SystemExit("sponsor_rail.json: stripe_checkout_url must be a https://buy.stripe.com/ link")
    seen = {}
    for s in slots:
        c = (s.get("checkout_url") or "").strip()
        if c and not c.startswith("https://buy.stripe.com/"):
            raise SystemExit(f"sponsor_rail.json: {s['id']} checkout_url must be a https://buy.stripe.com/ link")
        eff = c or top
        if eff:
            if eff in seen:
                raise SystemExit(f"sponsor_rail.json: {s['id']} and {seen[eff]} share one checkout link")
            seen[eff] = s["id"]
    return cfg


def checkout_for(cfg, s):
    """Per-slot live Payment Link, falling back to the top-level stripe_checkout_url."""
    return (s.get("checkout_url") or "").strip() or (cfg.get("stripe_checkout_url") or "").strip()


def slot_card(cfg, s):
    price = cfg["price_usd"]
    rail_label = "Top Rail" if s["rail"] == "top" else "Bottom Rail"
    own = checkout_for(cfg, s)
    data = f' data-checkout-url="{html.escape(own, quote=True)}"' if own else ""
    if s.get("name"):
        return (
            f'<article class="rail-slot taken"{data}><p class="rail-slot-id">{s["id"]} · {rail_label}</p>'
            f'<p class="rail-slot-name"><img src="{html.escape(s["logo"])}" alt="" width="20" height="20">'
            f'{html.escape(s["name"])}</p>'
            f'<p class="rail-slot-state"><span class="pill">Taken</span></p></article>'
        )
    checkout = checkout_for(cfg, s)
    if checkout:
        checkout_href = checkout + ("&" if "?" in checkout else "?") + f"client_reference_id=rail-{s['id'].lower()}"
        href = "#free-form"
        extra = (
            f' data-rail-slot="{html.escape(s["id"], quote=True)}"'
            f' data-checkout-href="{html.escape(checkout_href, quote=True)}"'
        )
    else:
        href = (
            "mailto:support@agentscouthq.com?subject="
            f"Sponsor%20Rail%20Slot%20{s['id']}%20(%24{price}%2Fmonth)"
        )
        extra = ""
    points = "".join(
        f"<li>{p}</li>" for p in (
            "Sitewide rail on 7,600+ pages",
            "Same-day review + 7-day pin",
            "FAQPage schema &amp; pros/cons",
            "Dual X account post: founder &amp; AgentScout",
            "Same-day indexing",
            "7-day launch report",
        )
    )
    return (
        f'<article class="rail-slot open"{data}>'
        f'<div class="rail-slot-left"><p class="rail-slot-id">{s["id"]} · {rail_label.upper()}</p>'
        f'<p class="rail-slot-price">${price}/month</p>'
        f'<p class="rail-slot-terms">Recurring · cancel anytime</p>'
        f'<p class="rail-slot-state"><a class="btn primary" href="{html.escape(href, quote=True)}"{extra}>Take this slot</a></p></div>'
        f'<div class="rail-slot-right"><p class="rail-slot-badge">MONTHLY + FAST-TRACK</p>'
        f'<ul class="rail-slot-points">{points}</ul></div></article>'
    )


def slot_options_html(cfg):
    """<option> list for the submit form rail_slot select. Taken slots stay visible and disabled."""
    parts = ['<option value="">Choose a slot</option>']
    for s in cfg["slots"]:
        rail = "Top Rail" if s["rail"] == "top" else "Bottom Rail"
        taken = bool(s.get("name"))
        label = f'{html.escape(s["id"])} · {rail}' + (" (taken)" if taken else "")
        disabled = " disabled" if taken else ""
        parts.append(
            f'<option value="{html.escape(s["id"], quote=True)}"{disabled}>{label}</option>'
        )
    return "".join(parts)


MAIL = '<a href="mailto:support@agentscouthq.com">support@agentscouthq.com</a>'


def steps_html():
    """Owner-approved Three-Step Self-Serve Signup Copy (Dec 24, 2026)."""
    return f"""    <div class="rail-signup">
      <h3>Sponsor Rail — Sitewide Placement ($39/mo + Fast-Track)</h3>
      <p>Put your AI tool or MCP server in front of builders across all 7,600+ AgentScout pages (6,710+ tools, 3,310+ MCP servers). Only <b>6 fixed slots</b> exist sitewide: <b>Top Rail (<code>T1</code>–<code>T3</code>)</b> and <b>Bottom Rail (<code>B1</code>–<code>B3</code>)</b>. Each slot shows your 20×20 icon, product name, and short category label linking directly to your site (<code>rel="sponsored noopener"</code>).</p>
      <p><b>How it works — live in 3 steps:</b></p>
      <ol class="rail-steps">
        <li><b>Pick a slot &amp; check out</b><br>Choose an open slot (<code>T1</code>–<code>T3</code> on the Top Rail or <code>B1</code>–<code>B3</code> on the Bottom Rail) and complete the <b>$39/month</b> recurring Stripe checkout — it includes the full Fast-Track launch package. Cancel anytime before your next renewal.</li>
        <li><b>Send your assets</b><br>Submit your official product name (max 18–22 characters), a short <b>category label</b> (2–4 words, e.g. <code>AI Code Agent</code>), a clean square logo/icon, and your HTTPS destination URL via the post-checkout details form — or email them to {MAIL}.</li>
      </ol>
      <p class="rail-callout">Already listed on AgentScout? We apply the full Fast-Track boost to your existing listing — profile refresh, 7-day featured pin, dual X posts, same-day re-indexing, and 7-day launch report — at no extra cost.</p>
      <ol class="rail-steps" start="3">
        <li><b>Quick policy check &amp; go live</b><br>We review every slot against our Ad Policy, apply the same-day Fast-Track boost, and take your sitewide rail live across all 7,600+ AgentScout pages <b>within 24 hours</b>. Every new slot includes a <b>7-day launch report</b> covering live links, X posts, and indexing confirmation.</li>
      </ol>
      <p class="note"><em>Slots are clearly labeled as sponsored and never affect organic directory rankings or review scores. By checking out, you agree to the <a href="#sponsor-ad-policy">Sponsor Rail Ad Policy</a> below. EU and UK buyers: paying starts delivery right away, which ends the 14-day cancellation right.</em></p>
    </div>"""


def policy_html():
    """Owner-approved AgentScout Sponsor Rail Ad Policy (Dec 24, 2026)."""
    return f"""    <div class="rail-policy" id="sponsor-ad-policy">
      <h3>AgentScout Sponsor Rail Ad Policy</h3>
      <p>This policy applies to AgentScout's 6 fixed sitewide Sponsor Rail Slots (<code>T1</code>–<code>T3</code> Top Rail and <code>B1</code>–<code>B3</code> Bottom Rail). It is written in plain language so you know exactly what we approve, what we reject, and how billing works.</p>
      <h4>1. What Sponsors Can &amp; Can't Say (Rail Labels &amp; Linked Pages)</h4>
      <p><b>Rail Labels &amp; Icons</b></p>
      <ul>
        <li><b>Official brand or product name only:</b> Use your real product or company name (e.g., <code>Acme AI</code>, <code>VectorMCP</code>). You may add an optional short 2–4 word category/service label alongside it (e.g., <code>VectorFlow · AI Code Agent</code>).</li>
        <li><b>Keep it short:</b> Labels are capped at <b>18–22 characters</b> (and a fixed max width) so the scrolling rail stays clean and readable on mobile and desktop.</li>
        <li><b>No spammy copy:</b> No fake urgency (<code>LIMITED TIME</code>, <code>ACT NOW</code>), clickbait, ALL-CAPS shouting, emoji clutter, superlatives (<code>#1 BEST AI</code>), or unverified claims.</li>
        <li><b>Clean official icon:</b> Provide a legible, high-contrast square logo or icon (rendered at <b>20×20px</b>). No flashing graphics, deceptive UI elements (like fake notification badges or play buttons), or third-party trademarks you don't own.</li>
      </ul>
      <p><b>Linked Landing Pages</b></p>
      <ul>
        <li><b>Match the label:</b> Your destination URL must go directly to the product or brand named in your rail label.</li>
        <li><b>Working HTTPS page:</b> Links must resolve cleanly over <code>https://</code> to a live, functional page that clearly explains what your product does.</li>
        <li><b>No deceptive behavior:</b> No cloaking, bait-and-switch redirects, pop-up or back-button traps, forced downloads, auto-playing audio, or phishing/malware payloads.</li>
        <li><b>Destination changes:</b> If you want to update your icon, label, or destination URL mid-subscription, email {MAIL}. Updates go through the same quick policy check before going live.</li>
      </ul>
      <p><b>Disclosure &amp; Editorial Independence</b></p>
      <ul>
        <li>Every Sponsor Rail slot is clearly labeled as sponsored and uses <code>rel="sponsored noopener"</code> on the outbound link.</li>
        <li>Paid placements never influence organic directory rankings, <code>/best/</code> or <code>/compare/</code> editorial inclusion, or review scores.</li>
      </ul>
      <h4>2. Prohibited Content</h4>
      <p>AgentScout is an independent directory for AI builders, developers, and teams. We do not accept Sponsor Rail placements promoting:</p>
      <ul>
        <li><b>Illegal, regulated, or harmful goods and services:</b> Anything unlawful under applicable law, including weapons, illicit drugs, counterfeit goods, or services designed to facilitate harm or fraud.</li>
        <li><b>Adult or NSFW content:</b> Pornography, explicit AI companion/NSFW generators, or adult-only services.</li>
        <li><b>Gambling and betting:</b> Online casinos, sportsbooks, prediction/betting schemes, or real-money wagering platforms.</li>
        <li><b>Crypto scams and unregistered investment schemes:</b> Token pumps, meme-coin promotions, "guaranteed return" trading bots, or unregistered financial/investment schemes.</li>
        <li><b>Malware, spyware, and abuse tools:</b> Credential harvesters, unauthorized scrapers, account-takeover tools, DDoS services, or software designed to bypass security controls without authorization.</li>
        <li><b>Hate, harassment, or deceptive impersonation:</b> Content promoting hate speech, harassment, doxxing, or impersonating another brand, product, or person.</li>
        <li><b>Non-AI spam and link farms:</b> Parked domains, SEO link farms, thin affiliate wrappers, or unrelated sites with no genuine relevance to AI tools, MCP servers, or software builders.</li>
      </ul>
      <p><b>Enforcement:</b> The AgentScout Team reserves the right to reject any submission before launch—or remove an active slot at any time—if it violates this policy, changes its landing page to prohibited content after approval, or otherwise degrades reader trust.</p>
      <h4>3. Billing, Cancellation &amp; Refund Terms ($39/Month Recurring Slots)</h4>
      <ul>
        <li><b>Recurring billing:</b> Each Sponsor Rail slot is a <b>$39/month</b> recurring subscription billed automatically via Stripe Checkout on your monthly renewal date.</li>
        <li><b>Cancel anytime:</b> You can cancel before your next renewal date through the <b>Stripe Customer Portal</b> (linked in your receipt email) or by emailing {MAIL}. When you cancel, your slot stays live through the end of your current paid billing period and will not renew.</li>
        <li><b>No partial-month or prorated refunds:</b> Once a billing cycle starts and your slot goes live, we do not issue partial-month or prorated refunds.</li>
        <li><b>When we issue a full refund:</b> You receive a <b>100% full refund</b> only if:
          <ol>
            <li>The AgentScout Team declines your submission during pre-launch policy review before your slot goes live, <b>or</b></li>
            <li>A technical outage on AgentScout prevents us from delivering your slot as promised.</li>
          </ol>
        </li>
        <li><b>Policy-violation removals:</b> If a live slot is removed after launch because it violates this policy (for example, swapping a clean landing page for prohibited or deceptive content), no refund is issued for the active billing period.</li>
        <li><b>EU and UK buyers:</b> By completing checkout, you agree that delivery starts right away, which ends the 14-day statutory cancellation right. Our pre-launch decline and outage refund guarantees above still apply.</li>
      </ul>
      <p>Full terms: <a href="refunds.html">refund policy</a>.</p>
      <p><b>Questions or slot changes?</b> Email <b>The AgentScout Team</b> at {MAIL}.</p>
    </div>"""


def section_html(cfg):
    price = cfg["price_usd"]
    cards = "\n      ".join(slot_card(cfg, s) for s in cfg["slots"])
    return f"""{START}
    <h2 id="rail-slots">Sponsor Rail Slots — ${price}/month</h2>
    <p class="note">Six fixed slots in the scrolling sponsor rails at the top and bottom of every page: three on the top rail (T1–T3), three on the bottom rail (B1–B3). Includes the full Fast-Track launch package, then renews at $39/month for your sitewide rail slot. Each slot shows your logo, name, and short category label, clearly marked as sponsored, and links to your site. Sponsorship never changes rankings or review scores.</p>
    <p class="rail-callout">Already listed on AgentScout? We apply the Fast-Track boost to your existing listing — profile refresh, 7-day pin, dual X posts, and 7-day report.</p>
    <div class="rail-slots">
      {cards}
    </div>
{steps_html()}
{policy_html()}
{END}
"""


def _is_form_rail_css_line(line):
    return line.startswith("    #rail-details") or line.startswith("    #free-form,#rail-details")


def strip_stale_rail_css(page):
    """Remove a stale rail CSS block with a linear scan, including leftover form rules."""
    start = page.find("    #rail-slots{")
    if start < 0:
        return page
    while start > 0:
        prev_nl = page.rfind("\n", 0, start - 1)
        line_start = 0 if prev_nl < 0 else prev_nl + 1
        if _is_form_rail_css_line(page[line_start:start]):
            start = line_start
            continue
        break
    marker = "    .rail-policy code,.rail-signup code{"
    marker_at = page.find(marker, start)
    if marker_at < 0:
        return page
    end = page.find("\n", marker_at)
    end = len(page) if end < 0 else end + 1
    while end < len(page):
        nl = page.find("\n", end)
        line_end = len(page) if nl < 0 else nl + 1
        if _is_form_rail_css_line(page[end:line_end]):
            end = line_end
            continue
        break
    return page[:start] + page[end:]


def refresh():
    cfg = load()
    page = open(PAGE).read()
    # submit.html is regenerated by build_tasks.submit_page; keep the rail
    # CSS in sync with RAIL_CSS (replace a stale copy, re-add if lost).
    if RAIL_CSS.strip() not in page and "</style>" in page:
        page = strip_stale_rail_css(page)
        page = page.replace("</style>", RAIL_CSS + "</style>", 1)
    block = section_html(cfg)
    if START in page and END in page:
        page = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", block, page, flags=re.S)
    elif ANCHOR in page:
        page = page.replace(ANCHOR, block + "\n" + ANCHOR, 1)
    else:
        raise SystemExit("submit.html: rail-slots markers and free-form anchor both missing")
    if 'id="rail_slot"' in page:
        opts = slot_options_html(cfg)
        page = re.sub(
            r'(<select id="rail_slot"[^>]*>).*?(</select>)',
            lambda m: m.group(1) + opts + m.group(2),
            page,
            count=1,
            flags=re.S,
        )
    open(PAGE, "w").write(page)
    taken = [s["id"] for s in cfg["slots"] if s.get("name")]
    print(f"sponsor rail slots refreshed: taken={taken or 'none'}")
    return cfg


if __name__ == "__main__":
    refresh()
