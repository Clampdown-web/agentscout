"""Shared live metrics (`api/metrics.json`) + reusable 5-tier package cards for submit.html.
Pricing and submissions live on submit.html. /sponsor.html is not generated; Cloudflare
Pages `_redirects` sends that path to submit.html."""
import json, html, os, glob, re
from datetime import datetime
import pacific

STRIPE_FAST_URL = "https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e"
STRIPE_FAST = STRIPE_FAST_URL
STRIPE_49 = "https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00"
STRIPE_99 = "https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01"
FAST_TRACK_INDEX_LINE = "Submitted to Google via sitemap the same day, and pinged to Bing and IndexNow."
X_CLAMPDOWN = "https://x.com/clampdown19"
X_AGENTSCOUT = "https://x.com/AgentScoutHQ"
REFUND_URL = "https://agentscouthq.com/refunds.html"
REFUND_LINE = (
    "Refunds: full refund on the $15 fast-track if we decline the tool or if it is not listed within 2 days of payment "
    "(no refund once it is live); full refund on a sponsorship before the slot starts, then a prorated refund "
    "or no refund; no refund on a Bot Store download unless it is broken or not as described and reported within 7 days. "
    f"Email support@agentscouthq.com. Policy: {REFUND_URL}"
)

PLACEMENT_PREVIEWS = {
    "fast_29": {
        "thumb": "thumb-latest",
        "label": "See where the $15 Fast-Track shows",
    },
    "featured_49": {
        "thumb": "thumb-homepage",
        "label": "See where the $49 Category Pin shows",
    },
    "sponsor_99": {
        "thumb": "thumb-homepage",
        "label": "See where the $99 Sitewide Sponsor shows",
    },
    "rail_39": {
        "thumb": "thumb-homepage",
        "label": "See where the $39/mo Sponsor Rail shows",
    },
}


def placement_preview_btn(pkg):
    """Compact preview control that opens the red-outline placement map."""
    spec = PLACEMENT_PREVIEWS[pkg]
    thumb = spec["thumb"]
    return (
        f'<button type="button" class="pkg-preview" data-placement-preview="{pkg}" '
        f'aria-haspopup="dialog" aria-controls="placement-lightbox" aria-label="{html.escape(spec["label"])}">'
        f'<picture>'
        f'<source srcset="assets/placement-previews/{thumb}.webp" type="image/webp">'
        f'<img src="assets/placement-previews/{thumb}.png" alt="" width="72" height="45" decoding="async">'
        f'</picture>'
        f'<span class="pkg-preview-copy">'
        f'<span class="pkg-preview-title">See where it shows</span>'
        f'<span class="pkg-preview-sub">View placement map</span>'
        f'</span>'
        f'<span class="pkg-preview-go" aria-hidden="true">↗</span>'
        f'</button>'
    )


def placement_lightbox_html():
    """Accessible lightbox shell. placement-preview.js fills the map and tabs."""
    return (
        '<div id="placement-lightbox" class="plb" hidden>'
        '<style id="plb-layout">#placement-lightbox .plb-head{display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:12px;row-gap:4px;align-items:center;flex:none}#placement-lightbox .plb-head .plb-kicker{grid-column:1;grid-row:1;margin:0}#placement-lightbox .plb-head h2{grid-column:1;grid-row:2;min-width:0;margin:0;text-align:left;overflow-wrap:break-word}#placement-lightbox .plb-head .plb-close{grid-column:2;grid-row:1/3;align-self:start}#placement-lightbox .plb-tabs,#placement-lightbox .plb-note{flex:none}#placement-lightbox .plb-body{min-height:0;flex:1 1 auto}@media(max-height:500px){#placement-lightbox{padding:8px}#placement-lightbox .plb-head{padding:8px 16px 6px;max-height:none}#placement-lightbox .plb-tabs{padding-bottom:6px}#placement-lightbox .plb-note{padding:4px 16px 8px}}html[data-theme=light] #placement-lightbox .plb-dialog{background:var(--card);color:var(--text)}html[data-theme=light] #placement-lightbox .plb-head h2,html[data-theme=light] #placement-lightbox .plb-close{color:var(--text)}html[data-theme=light] #placement-lightbox .plb-head .plb-kicker{color:#0369a1}html[data-theme=light] #placement-lightbox .plb-tab:not([aria-selected=true]){color:var(--muted);background:var(--card);border-color:var(--box-line)}html[data-theme=light] #placement-lightbox .plb-note{color:var(--muted)}</style>'
        '<div class="plb-backdrop" data-plb-close></div>'
        '<div class="plb-dialog" role="dialog" aria-modal="true" aria-labelledby="plb-title" tabindex="-1">'
        '<div class="plb-head">'
        '<p class="plb-kicker">Placement preview</p>'
        '<h2 id="plb-title">Where this package <span class="hl">appears</span></h2>'
        '<button type="button" class="plb-close" aria-label="Close placement preview">×</button>'
        '</div>'
        '<div class="plb-tabs" role="tablist" aria-label="Placement maps" hidden>'
        '<button type="button" class="plb-tab" role="tab" id="plb-tab-home" data-map="home" '
        'aria-controls="plb-panel" aria-selected="true">Homepage</button>'
        '<button type="button" class="plb-tab" role="tab" id="plb-tab-latest" data-map="latest" '
        'aria-controls="plb-panel" aria-selected="false" tabindex="-1">Latest tools &amp; category page</button>'
        '</div>'
        '<div class="plb-body" id="plb-panel" role="tabpanel">'
        '<img id="plb-img" alt="" width="1280" height="1544" decoding="async">'
        '</div>'
        '<p class="plb-note">Each red outline marks a paid placement. Close the preview to return to the same package.</p>'
        '</div></div>'
        '<script defer src="placement-preview.js"></script>'
    )


def pay_note(prefix=""):
    """EU/UK immediate-delivery line and the refund policy, placed by a pay button."""
    href = f"{prefix}refunds.html"
    return (
        '<p class="paynote" style="flex:1 1 100%;min-width:0;max-width:100%;width:100%;box-sizing:border-box;'
        'margin:8px auto 0;white-space:normal;overflow-wrap:anywhere;font-size:13px;line-height:1.45;text-align:center;color:var(--muted)">'
        "EU and UK buyers: paying starts delivery right away, which ends the 14-day cancellation right. "
        f'<a href="{href}">Refund policy</a>.</p>'
    )

def fmt(n): return f"{int(n):,}"

def other_directory_boost(path="data/competitor_listing_prices.json"):
    """Price and duration for the generic boost comparison. Names stay off HTML."""
    data = json.load(open(path, encoding="utf-8"))
    matches = [
        ent for ent in (data.get("entries") or [])
        if ent.get("id") == "aiagentsdirectory-boost"
        or (
            ent.get("name") == "AI Agents Directory"
            and "boost" in str(ent.get("offer") or "").lower()
        )
    ]
    if len(matches) != 1:
        raise SystemExit(
            "build_sponsor: expected one AI Agents Directory boost entry in competitor_listing_prices.json"
        )
    ent = matches[0]
    price = ent.get("price_usd")
    days = ent.get("duration_days")
    if isinstance(price, bool) or not isinstance(price, int) or price < 0:
        raise SystemExit("build_sponsor: boost entry needs an integer price_usd")
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise SystemExit("build_sponsor: boost entry needs an integer duration_days")
    return price, days, ent

def other_directory_boost_subline(path="data/competitor_listing_prices.json"):
    price, days, ent = other_directory_boost(path)
    line = (
        f"4x+ longer category pin for $34 more — while other directories charge ${price} for {days}-day boosts."
    )
    blob = line.lower()
    name = str(ent.get("name") or "").strip()
    url = str(ent.get("url") or "").strip()
    if name and name.lower() in blob:
        raise SystemExit(f"build_sponsor: boost line named a competitor: {name}")
    if url and url.lower() in blob:
        raise SystemExit("build_sponsor: boost line included a competitor URL")
    return line

def launch_pack_html():
    """No standalone directory-submission checkout."""
    return ""

def load_metrics(t):
    import build_counts
    c = build_counts.write(t)
    a = build_counts.analytics()
    total = c["tools"]
    cats = c["categories"]
    mcp_cnt = c["mcp_servers"]
    pages = c["pages_sitemap"]
    fol = c["followers"]

    pt_now = pacific.now()
    updated_iso = pt_now.strftime("%Y-%m-%d")
    updated_display = pt_now.strftime("%b %-d, %Y")

    metrics = {
        "updated": updated_iso,
        "updated_display": updated_display,
        "tools_count": total,
        "mcp_servers_count": mcp_cnt,
        "categories_count": cats,
        "indexed_pages_count": pages,
        "pages_count": pages,
        "mcp_count": mcp_cnt,
        "pageviews_7d": a["pageviews_7d"],
        "x_clampdown19_followers": fol["clampdown19"],
        "x_agentscouthq_followers": fol["agentscouthq"],
        "x_combined_followers": fol["combined"],
        "weekly_visitors_ga4": a["weekly_visitors_ga4"],
        "weekly_external_arrivals": a["weekly_external_arrivals"],
        "weekly_page_views": a["weekly_page_views"],
        "pageviews_30d": a["pageviews_30d"],
        "active_users_30d": a["active_users_30d"],
        "gsc_impressions_7d": a["gsc_impressions_7d"],
        "packages": {
            "free": {"name": "Free Community Listing", "price_usd": 0, "billing": "free", "color": "#14b8a6", "url": "https://agentscouthq.com/submit.html#free-form"},
            "fast_track_29": {"name": "Fast-Track + 7-Day Launch Boost", "price_usd": 15, "billing": "one-time", "color": "#0ea5e9", "stripe_url": STRIPE_FAST_URL, "x_money": "@clampdown19"},
            "featured_49": {"name": "30-Day Category Pin + Sponsored SEO/AEO Placement", "price_usd": 49, "billing": "one-time (30 days + permanent SEO/AEO)", "color": "#0ea5e9", "stripe_url": STRIPE_49, "x_money": "@clampdown19"},
            "weekly_sponsor_99": {"name": "1-Week Sitewide Sponsor + Newsletter Top Slot", "price_usd": 99, "billing": "one-time (7 days)", "color": "#ec4899", "stripe_url": STRIPE_99, "x_money": "@clampdown19"}
        }
    }
    os.makedirs("api", exist_ok=True)
    open("api/metrics.json", "w").write(json.dumps(metrics, indent=2) + "\n")
    build_counts.mirror_site_metrics(c, metrics)
    build_counts.patch_origin_sentence(c)
    return metrics

def packages_grid(t, m=None, on_submit=False):
    """Reusable 5-tier visual pricing cards (`2x2` grid on desktop, `1x4` on mobile) for /submit.html."""
    if m is None:
        m = load_metrics(t)
    free_href = "#free-form" if on_submit else "submit.html#free-form"
    free_label = "Jump to Free Submit Form ↓" if on_submit else "Submit Free ($0) →"
    boost_sub = other_directory_boost_subline()
    return f'''<div class="pkg-grid" id="packages">
    <div class="pkg-card" id="tier-free" data-pkg-card="free">
      <div>
        <div class="pkg-top">
          <span class="pkg-chip"><svg class="npico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="14" height="14"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M14.7 6.3a4 4 0 0 0-5.4 5.1L3 17.7 6.3 21l6.3-6.3a4 4 0 0 0 5.1-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/></svg>✓ 100% Free Forever</span>
        </div>
        <h3>Free Community Listing</h3>
        <div class="pkg-price"><span class="pkg-amt">$0</span><span class="pkg-per">forever · no card required</span></div>
        <p class="pkg-sub">Get your AI agent tool or MCP server indexed in the public AgentScout directory at zero cost.</p>
        <ul class="pkg-list">
          <li><span class="pkg-chk">✓</span><span><b>30-day review:</b> Every link and description verified by our editorial team</span></li>
          <li><span class="pkg-chk">✓</span><span><b>Permanent <code style="font-size:12.5px">/tools/&lt;slug&gt;.html</code> page</b> with full <code style="font-size:12.5px">SoftwareApplication</code> JSON-LD schema, submitted to Google via our sitemap, and pinged to Bing and IndexNow.</span></li>
          <li><span class="pkg-chk">✓</span><span><b>AI &amp; MCP discovery:</b> Listed in <code style="font-size:12.5px">llms.txt</code> and searchable via our MCP server (<code style="font-size:12.5px">com.agentscouthq/directory</code>)</span></li>
          <li><span class="pkg-chk">✓</span><span><b><code style="font-size:12.5px">✓ Submitted by maker</code> badge:</b> Plus free embeddable README / website badge &amp; one free edit</span></li>
        </ul>
      </div>
      <div class="pkg-foot">
        <a class="btn primary pkg-cta pkg-cta-free" href="{free_href}">{free_label}</a>
      </div>
    </div>

    <div class="pkg-card pkg-fast" id="tier-fast-track" data-pkg-card="fast_29">
      <div>
        <div class="pkg-top">
          <span class="pkg-chip"><svg class="npico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="14" height="14"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>⚡ FAST-TRACK LAUNCH · $15 ONE-TIME</span>
        </div>
        <h3>Fast-Track + 7-Day Launch Boost</h3>
        <div class="pkg-price"><span class="pkg-amt">$15</span><span class="pkg-per">one-time · 7-day featured boost</span></div>
        <p class="pkg-sub">Skip the review queue today, get a 7-day featured launch pin, and launch to builders on X.</p>
        <ul class="pkg-list">
          <li><span class="pkg-chk pkg-chk-fast">⚡</span><span><b>Same-day priority review:</b> Skip the 30-day queue and go live in our very next batch today</span></li>
          <li><span class="pkg-chk pkg-chk-fast">⚡</span><span><b>7-day featured launch pin:</b> Latest tools (<a href="new.html">/new.html</a>) + category Featured pin for 7 full days</span></li>
          <li><span class="pkg-chk pkg-chk-fast">⚡</span><span><b>Full profile enrichment:</b> Custom FAQ Page schema + pros/cons &amp; pricing breakdown written from your docs</span></li>
          <li><span class="pkg-chk pkg-chk-fast">⚡</span><span><b>Launch post on X:</b> Dedicated launch post on <a href="{X_AGENTSCOUT}" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a> and <a href="{X_CLAMPDOWN}" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> with a branded launch visual or product artwork alongside your launch threads</span></li>
          <li><span class="pkg-chk pkg-chk-fast">⚡</span><span><b>{FAST_TRACK_INDEX_LINE}</b></span></li>
        </ul>
      </div>
      <div class="pkg-foot">
        {placement_preview_btn("fast_29")}
        <a class="btn primary pkg-cta pkg-cta-fast" href="{STRIPE_FAST_URL}" target="_blank" rel="noopener noreferrer">Fast-Track for $15 via Stripe →</a>
        {pay_note("")}
        <div class="pkg-xmoney">Or pay <b>$15</b> via <b>X Money</b> to <a href="{X_CLAMPDOWN}" target="_blank" rel="noopener noreferrer">@clampdown19</a></div>
      </div>
    </div>

    <div class="pkg-card pkg-featured" id="tier-category-pin" data-pkg-card="featured_49">
      <div>
        <div class="pkg-top">
          <span class="pkg-chip"><svg class="npico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="14" height="14"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 2l2.4 7.2H22l-6 4.6 2.3 7.2L12 16.5 5.7 21l2.3-7.2-6-4.6h7.6z"/></svg>★ MOST POPULAR · BEST VALUE · $49 ONE-TIME</span>
        </div>
        <h3>30-Day Category Pin + Sponsored SEO/AEO Placement</h3>
        <div class="pkg-price"><span class="pkg-amt">$49</span><span class="pkg-per">one-time · 30-day pin + labeled Sponsored spot</span></div>
        <p class="pkg-sub">{boost_sub}</p>
        <ul class="pkg-list">
          <li><span class="pkg-chk pkg-chk-pop">★</span><span><b>Everything in $15 Fast-Track, upgraded to 30 days:</b> Full <b>30-day</b> top category pin + homepage Featured Makers strip</span></li>
          <li><span class="pkg-chk pkg-chk-pop">★</span><span><b>Labeled Sponsored spot:</b> a labeled Sponsored spot on related <a href="best/">/best/</a> and <a href="compare/">/compare/</a> pages, kept separate from our rankings</span></li>
          <li><span class="pkg-chk pkg-chk-pop">★</span><span><b>Labeled sponsored entry:</b> a labeled sponsored entry in our AI feeds and MCP search (<code style="font-size:12.5px">com.agentscouthq/directory</code>). Our rankings are never paid, and sponsored spots are always labeled.</span></li>
          <li><span class="pkg-chk pkg-chk-pop">★</span><span><b>Dual X spotlight + Newsletter:</b> Dedicated spotlight across <b>both</b> <a href="{X_CLAMPDOWN}" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> &amp; <a href="{X_AGENTSCOUT}" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a> (<span data-live-x-followers>{fmt(m["x_combined_followers"])}</span> combined followers) + Wednesday newsletter highlight</span></li>
        </ul>
      </div>
      <div class="pkg-foot">
        {placement_preview_btn("featured_49")}
        <a class="btn primary pkg-cta pkg-cta-pop" href="{STRIPE_49}" target="_blank" rel="noopener noreferrer">Get Featured for $49 via Stripe →</a>
        {pay_note("")}
        <div class="pkg-xmoney">Or pay <b>$49</b> via <b>X Money</b> to <a href="{X_CLAMPDOWN}" target="_blank" rel="noopener noreferrer">@clampdown19</a></div>
      </div>
    </div>

    <div class="pkg-card pkg-vip" id="tier-sponsor" data-pkg-card="sponsor_99">
      <div>
        <div class="pkg-top">
          <span class="pkg-chip"><svg class="npico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="14" height="14"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>🔥 1 EXCLUSIVE SLOT · 7 DAYS · $99 ONE-TIME</span>
        </div>
        <h3>1-Week Sitewide Sponsor + Newsletter Top Slot</h3>
        <div class="pkg-price"><span class="pkg-amt">$99</span><span class="pkg-per">one-time · 7 days · 1 exclusive slot</span></div>
        <p class="pkg-sub">Own the exclusive sitewide top sponsor banner across every page on AgentScout plus the #1 newsletter slot.</p>
        <ul class="pkg-list">
          <li><span class="pkg-chk pkg-chk-vip">🔥</span><span><b>Everything in $49 Category Pin included:</b> Full 30-day category pin + a labeled Sponsored spot on related <code style="font-size:12.5px">/best/</code> &amp; <code style="font-size:12.5px">/compare/</code> pages</span></li>
          <li><span class="pkg-chk pkg-chk-vip">🔥</span><span><b>7-day Sitewide Top Sponsor Bar:</b> Exclusive banner across all <b data-live-pages>{fmt(__import__("build_counts").exact_pages(m["indexed_pages_count"]))}</b> pages + homepage <code style="font-size:12.5px">#makers</code> showcase</span></li>
          <li><span class="pkg-chk pkg-chk-vip">🔥</span><span><b>Newsletter #1 Top Slot:</b> Primary “Sponsored by” banner (logo, pitch &amp; CTA) at the top of Wednesday&#x27;s <a href="newsletter.html">AgentScout Weekly</a> (first-come, first-served — if booked, you still get everything else plus the next available top-10 Coming in Hot spot, like #2 or #3)</span></li>
          <li><span class="pkg-chk pkg-chk-vip">🔥</span><span><b>2x X Spotlight Threads:</b> Launch-day + weekend spotlight across <a href="{X_CLAMPDOWN}" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> &amp; <a href="{X_AGENTSCOUT}" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a> (<span data-live-x-followers>{fmt(m["x_combined_followers"])}</span> combined reach)</span></li>
        </ul>
      </div>
      <div class="pkg-foot">
        {placement_preview_btn("sponsor_99")}
        <a class="btn primary pkg-cta pkg-cta-vip" href="{STRIPE_99}" target="_blank" rel="noopener noreferrer">Book 1-Week Sponsor ($99) →</a>
        {pay_note("")}
        <div class="pkg-xmoney">Or pay <b>$99</b> via <b>X Money</b> to <a href="{X_CLAMPDOWN}" target="_blank" rel="noopener noreferrer">@clampdown19</a></div>
      </div>
    </div>
  </div>'''

def live_metrics_script(d="", catalog=True):
    """Refresh the printed counts from api/metrics.json.

    catalog=False skips api/tools.json. That file is the full directory (megabytes).
    Submit's lede is the LCP element, and rewriting it when the catalog arrives
    pushes LCP out past the download. metrics.json already carries the same counts.
    """
    assign = "els[i].textContent=val" if catalog else "if(els[i].textContent!==val)els[i].textContent=val"
    tail = ""
    if catalog:
        tail = (
            f'function toolsLater(){{fetch("{d}api/tools.json",{{cache:"no-cache"}}).then(function(r){{return r.ok?r.json():null}}).then(function(payload){{if(!payload||!payload.count)return;setAll("[data-live-tools]",fmt(payload.count));if(Array.isArray(payload.tools)){{var mcp=payload.tools.filter(function(x){{return x.category==="MCP servers"}}).length;if(mcp)setAll("[data-live-mcp]",fmt(mcp))}}}}).catch(function(){{}})}}'
            'function asAfterPaint(fn){var ran=false;function go(){if(ran)return;ran=true;setTimeout(fn,0)}try{var po=new PerformanceObserver(function(list){var es=list.getEntries();for(var i=0;i<es.length;i++)if(es[i].name==="first-contentful-paint")go()});po.observe({type:"paint",buffered:true})}catch(e){}addEventListener("load",function(){setTimeout(go,5000)})}asAfterPaint(toolsLater);'
        )
    return (
        f'<script data-live-metrics>(function(){{function fmt(n){{return Number(n).toLocaleString("en-US")}}function setAll(sel,val){{var els=document.querySelectorAll(sel);for(var i=0;i<els.length;i++){assign}}}'
        f'fetch("{d}api/metrics.json",{{cache:"no-cache"}}).then(function(r){{return r.ok?r.json():null}}).then(function(m){{if(!m)return;if(m.tools_count)setAll("[data-live-tools]",fmt(m.tools_count));if(m.tools_count)setAll("[data-live-tools-k]",fmt(m.tools_count));if(m.mcp_servers_count)setAll("[data-live-mcp]",fmt(m.mcp_servers_count));if(m.categories_count)setAll("[data-live-cats]",fmt(m.categories_count));if(m.indexed_pages_count)setAll("[data-live-pages]",fmt(m.indexed_pages_count));if(m.indexed_pages_count)setAll("[data-live-pages-k]",fmt(m.indexed_pages_count));if(m.x_clampdown19_followers)setAll("[data-live-clampdown]",fmt(m.x_clampdown19_followers));if(m.x_combined_followers)setAll("[data-live-x-followers]",fmt(m.x_combined_followers));if(m.pageviews_30d)setAll("[data-live-pv30]",fmt(m.pageviews_30d)+"+");if(m.weekly_page_views)setAll("[data-live-pv7]",fmt(m.weekly_page_views)+"+");if(m.updated_display)setAll("[data-live-updated]",m.updated_display);}}).catch(function(){{}});{tail}}})()</script>'
    )

def build(t):
    # Pricing cards are written by build_tasks.submit_page. This builder only
    # refreshes api/metrics.json and must not write sponsor.html.
    load_metrics(t)
    if os.path.exists("sponsor.html"):
        os.remove("sponsor.html")
    return


if __name__ == "__main__":
    build(json.load(open("tools.json")))
    print("api/metrics.json built")


def tiers_html(m, on_submit=False):
    return packages_grid([], m=m, on_submit=on_submit)

def live_metrics_js(d=""):
    return live_metrics_script(d)

page = build

BAR_START, BAR_END = "<!--SPONSORBAR-START-->", "<!--SPONSORBAR-END-->"
e = lambda x: html.escape(str(x or ""))

def bar_html(sp, depth=""):
    logo = f'<img src="{e(sp["logo"])}" alt="" width="20" height="20" style="border-radius:5px;flex:none">' if sp.get("logo") else ""
    # Slim in-flow bar under the header, above the hero. Not fixed, so it stays clear of the
    # $39/mo top and bottom Sponsor Rails (sticky top tape + fixed bottom tape).
    return (f'{BAR_START}<div id="sponsorbar" role="complementary" aria-label="Sponsor" style="display:flex;align-items:center;gap:10px;'
      'width:100%;max-width:100%;box-sizing:border-box;margin:0;padding:6px 16px;border:0;border-bottom:1px solid var(--line);'
      'border-radius:0;background:var(--card);box-shadow:none;font-size:13px;line-height:20px;color:var(--text)">'
      '<span style="font-size:11px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--faint);flex:none">Sponsor</span>'
      f'<a href="{e(sp["url"])}" target="_blank" rel="sponsored nofollow noopener noreferrer" style="display:flex;align-items:center;gap:8px;min-width:0;flex:1 1 auto;color:inherit;text-decoration:none">{logo}'
      f'<span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis"><b>{e(sp["name"])}</b>: {e(sp["pitch"])}</span></a>'
      '<button type="button" aria-label="Hide sponsor" onclick="try{localStorage.setItem(\'as_sponsorbar\',\'0\')}catch(e){}this.parentNode.remove()" '
      'style="flex:none;width:28px;height:28px;border:0;border-radius:50%;background:transparent;color:var(--muted);cursor:pointer;font-size:16px;line-height:28px">×</button></div>'
      '<script>try{if(localStorage.getItem("as_sponsorbar")==="0"){var b=document.getElementById("sponsorbar");b&&b.remove()}}catch(e){}</script>'
      f'{BAR_END}')

def apply_bar(enabled=False):
    sp = json.load(open("data/sponsor_bar.json")) if os.path.exists("data/sponsor_bar.json") else {}
    ready = enabled and all(sp.get(k) for k in ("name", "pitch", "url"))
    rx = re.compile(re.escape(BAR_START) + ".*?" + re.escape(BAR_END), re.S)
    n = 0
    for f in glob.glob("**/*.html", recursive=True):
        if f in ("outreach-tracker.html",) or f.startswith(("app/", "node_modules/", "preview/")):
            continue
        s2 = open(f, errors="ignore").read()
        o = s2
        s2 = rx.sub("", s2)
        if ready and 'http-equiv="refresh"' not in s2:
            d = "../" * f.count("/")
            bar = bar_html(sp, d)
            if "</nav>" in s2:
                s2 = s2.replace("</nav>", "</nav>" + bar, 1)
                n += 1
            elif "</body>" in s2:
                s2 = s2.replace("</body>", bar + "</body>", 1)
                n += 1
        if s2 != o:
            open(f, "w").write(s2)
    return n
