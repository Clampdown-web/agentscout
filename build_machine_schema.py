"""Product, Article, and ItemList JSON-LD for Ahrefs Machine Readability.

Tool pages already emit SoftwareApplication, FAQPage, and BreadcrumbList.
Ahrefs still looks for a Product item (name, image, description, offers).
Task and guide pages that read as articles need Article markup.
The catalogue tool page was classified as a category page, so it also
gets an ItemList of the alternatives already shown on the page.

Prices, ratings, and review counts are never invented. Offers reuse
verified SoftwareApplication offers, a parsed price already on the
listing, or $0 when the maker states the tool is free or open source.
"""
from __future__ import annotations

import json
import os
import re
from copy import deepcopy

B = "https://agentscouthq.com/"
ORG = {"@type": "Organization", "name": "AgentScout", "url": B}
ORG_PUBLISHER = {
    "@type": "Organization",
    "name": "AgentScout",
    "url": B,
    "logo": {"@type": "ImageObject", "url": B + "logo-square.png"},
}
LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
PRICE_RE = re.compile(r"(?:US)?\$\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)")
FREE_PRICING = re.compile(
    r"(?i)^(open(\s|-)?source|open(\s|-)?weights|open(\s|-)?standard|free\b|source-available)"
)
SKIP_PRICE = {"", "see site", "unknown", "not verified", "n/a", "none"}
ONGOING_FREE_RE = re.compile(
    r"(?i)("
    r"free\s+(plan|tier|forever)|"
    r"\$0(?!\.\d)(?:\s*/\s*mo(?:nth)?|\s+forever|\s+a\s+month)?|"
    r"\bfree\s*\$0\b|"
    r"(?:^|[;,:]\s*)free\b(?!\s+(trial|preview|demo|credits?))|"
    r"\bfree\s+to\s+(use|self-host)\b|"
    r"\bindividuals are free\b|"
    r"\bfree and open source\b|"
    r"\b\d+\s+free\s+\w+\s+a\s+day\b|"
    r"\bfree daily quota\b|"
    r"\bfree allowance\b"
    r")"
)
TRIAL_OR_PREVIEW_RE = re.compile(
    r"(?i)\b(free\s+trial|free\s+preview|free\s+demo|preview-only|\d+[-\s]?day\s+(free\s+)?trial|\d+\s+days?\s+free)\b"
)
CREDIT_CONTEXT_RE = re.compile(
    r"(?i)("
    r"free\s+(usage|credits?)|"
    r"starter\s+credits?|"
    r"sign-?up\s+credits?|"
    r"trial\s+credits?|"
    r"welcome\s+credits?|"
    r"data\s+credits|"
    r"onboarding\s+bonus|"
    r"credits?\s*\(\s*\$|"
    r"\$\s*[\d,.]+\s+(of\s+|in\s+)?(free\s+)?(usage|credits?)|"
    r"free\s+credits?\s*\("
    r")"
)
AMOUNT = r"(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)"
PLAN_PRICE_RE = re.compile(
    rf"(?:(?:US)?\$|USD\s*)\s*{AMOUNT}"
    r"(?:\s*/\s*(?:mo|month|user|seat|yr|year)|\s+(?:a|per)\s+month|\s+monthly\b)",
    re.I,
)
MONTHLY_PREFIX_RE = re.compile(
    rf"(?i)\bmonthly\s+(?:(?:US)?\$|USD\s*)\s*{AMOUNT}"
)
PAREN_MONTHLY_RE = re.compile(r"\(([^)]*\bmonthly\b[^)]*)\)", re.I)
YEARLY_MONTHLY_OFFER_RE = re.compile(
    rf"(?i)(?:(?:US)?\$|USD\s*)\s*{AMOUNT}\s*/\s*(?:user/)?mo(?:nth)?\s+yearly\s*"
    rf"\(\s*(?:(?:US)?\$|USD\s*)\s*{AMOUNT}\s+monthly\)"
)
OPTIONAL_ADDON_RE = re.compile(r"(?i)\boptional\b.{0,48}\badd-?ons?\b")
ADDON_CLAUSE_RE = re.compile(
    r"(?i)("
    r"\boptional\b.{0,48}\badd-?ons?\b|"
    r"\badd-?ons?\b|"
    r"\bextra\s+(?:seat|member|user)s?\b|"
    r"\beach\s+extra\b|"
    r"\bper\s+extra\s+(?:seat|member|user)\b|"
    r"^\s*storage\b|"
    r"\bstorage\s+add-?on\b"
    r")"
)
NON_USD_RE = re.compile(r"(?i)\b(usdc|usdt|eur|€|gbp|£)\b")


def schema_text(value):
    text = str(value or "")
    text = re.sub(r"<[^>]*>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def dump_ld(data):
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def ld_script(data):
    return '<script type="application/ld+json">' + dump_ld(data) + "</script>"


def _availability(tool):
    maturity = str(tool.get("maturity") or "").lower()
    if tool.get("repo_archived") or maturity.startswith(("archived", "discontinued")):
        return "https://schema.org/Discontinued"
    if str(tool.get("link_status") or "").strip().lower() == "dead":
        return "https://schema.org/Discontinued"
    return "https://schema.org/InStock"


def _offer_list(offers):
    if isinstance(offers, list):
        return [o for o in offers if isinstance(o, dict)]
    if isinstance(offers, dict):
        return [offers]
    return []


def _with_availability(offers, availability):
    out = []
    for offer in offers:
        item = deepcopy(offer)
        item.setdefault("@type", "Offer")
        item.setdefault("priceCurrency", "USD")
        item.setdefault("availability", availability)
        out.append(item)
    return out


def _pricing_blob(tool):
    pricing = str(tool.get("pricing") or "").strip()
    detail = str(tool.get("pricing_detail") or "").strip()
    return pricing, detail, (pricing + " " + detail).strip()


def _window(text, start, end, radius=48):
    return text[max(0, start - radius) : min(len(text), end + radius)]


def _is_credit_amount(text, match):
    before = text[max(0, match.start() - 28) : match.start()]
    after = text[match.end() : min(len(text), match.end() + 32)]
    if re.search(r"(?i)^\s*(/\s*(mo|month|yr|year)|a month|per month)", after):
        return False
    if re.search(r"(?i)^\s*(of\s+|in\s+)?(free\s+|starter\s+|sign-?up\s+|trial\s+|welcome\s+|data\s+)?(usage|credits?)\b", after):
        return True
    if re.search(r"(?i)(free|starter|sign-?up|trial|welcome|data)\s+(usage|credits?)\s*(\(|of|in|:)?\s*$", before):
        return True
    if re.search(r"(?i)credits?\s*\(\s*$", before):
        return True
    return False


NEGATED_FREE_RE = re.compile(
    r"(?i)("
    r"\b(no|not|without)\b.{0,28}\bfree\s+(tier|plan)\b|"
    r"\bno\s+\$0\s+plan\b|"
    r"\bnot an ongoing free plan\b|"
    r"\bthere is no free\b"
    r")"
)
TRIAL_TIER_RE = re.compile(r"(?i)\b(trial|preview)\b")
ANNUAL_EQUIV_RE = re.compile(
    r"(?i)(billed\s+(yearly|annually|annual)|annual(?:ly)?\s+billing|"
    r"/\s*mo(?:nth)?\s+(yearly|annually|annual)|when billed yearly|"
    r"yearly-equivalent|/\s*mo\s+yearly)"
)


def _zero_is_fee_trial_or_credit(text):
    blob = text or ""
    for match in re.finditer(r"\$0(?!\.\d)", blob):
        window = blob[max(0, match.start() - 36) : match.end() + 36].lower()
        if re.search(r"fee|trial|preview|no \$0|until", window):
            return True
        if re.search(r"\$0\s+(?:of\s+|in\s+)?(?:free\s+)?credits?", window):
            return True
    return False


def _positive_ongoing_free(text):
    blob = text or ""
    if not blob or NEGATED_FREE_RE.search(blob):
        # A negated phrase can sit next to a real free plan, so keep scanning
        # unless the only free language is the negation itself.
        pass
    for match in re.finditer(
        r"(?i)free\s+(plan|tier|forever)|(?:^|[;,:.(]\s*)free\b|\$0(?!\.\d)\s*/\s*mo|free\s+to\s+(use|self-host)|individuals are free|free and open source|\bfree daily quota\b|\bfree allowance\b",
        blob,
    ):
        window = blob[max(0, match.start() - 28) : match.end() + 28]
        if NEGATED_FREE_RE.search(window):
            continue
        after = blob[match.end() : match.end() + 36]
        if re.search(r"(?i)^\s*(\d+[-\s]?(hour|day|second)|trial|preview|demo|credits?|azure\b|starter\s+(?:credits?|access))", after):
            continue
        if match.group(0).lower().startswith("$0") and _zero_is_fee_trial_or_credit(window):
            continue
        return True
    if re.search(r"(?i)\b\d+\s+free\s+\w+\s+a\s+day\b|\bfree daily quota\b|\bfree allowance\b", blob):
        return True
    for match in re.finditer(r"\$0(?!\.\d)", blob):
        window = blob[max(0, match.start() - 36) : match.end() + 36]
        if _zero_is_fee_trial_or_credit(window) or NEGATED_FREE_RE.search(window):
            continue
        return True
    return False


def genuinely_free(tool):
    """True only for free, open-source, or an explicit ongoing free tier."""
    pricing, detail, blob = _pricing_blob(tool)
    pricing_l = pricing.lower()
    if pricing_l in SKIP_PRICE and (not detail or detail.lower() in SKIP_PRICE):
        return False
    if FREE_PRICING.search(pricing) or pricing_l in {
        "free",
        "open source",
        "open source + cloud",
        "open weights",
        "open standard",
        "source-available",
        "source-available + cloud",
    }:
        return True
    if re.search(r"(?i)\$0(?!\.\d)\s+until\b", blob):
        return False
    if NEGATED_FREE_RE.search(blob) and not _positive_ongoing_free(detail or pricing):
        return False
    return _positive_ongoing_free(detail) or _positive_ongoing_free(pricing)


def offer_is_trial(offer):
    """Skip a copied offer only when a $0 tier name itself says trial or preview."""
    price = str(offer.get("price", "")).strip()
    if price not in {"0", "0.0", "0.00"}:
        return False
    return bool(TRIAL_TIER_RE.search(str(offer.get("name") or "")))


def offer_is_free_plan(offer):
    if str(offer.get("price", "")).strip() not in {"0", "0.0", "0.00"}:
        return False
    return not offer_is_trial(offer)


class _Span:
    def __init__(self, start, end):
        self._start = start
        self._end = end

    def start(self):
        return self._start

    def end(self):
        return self._end


def _annual_equivalent(text, match):
    after = text[match.end() : match.end() + 48]
    before = text[max(0, match.start() - 28) : match.start()]
    left = text.rfind("(", 0, match.start())
    if left != -1 and ")" not in text[left : match.start()]:
        right = text.find(")", match.end())
        if right != -1:
            chunk = text[left : right + 1]
            if re.search(r"(?i)\bmonthly\b", chunk) and not re.search(r"(?i)yearly|annually|annual", chunk):
                return False
            if re.search(r"(?i)yearly|annually|annual", chunk):
                return True
    if re.match(r"(?i)\s*(?:billed\s+)?monthly\b", after):
        return False
    paren = re.match(r"\s*\(([^)]*)\)", after)
    if paren:
        inner = paren.group(1)
        if re.search(r"\$", inner) and re.search(r"(?i)yearly|annually|annual", inner):
            return False
    if re.match(r"(?i)\s*(/\s*mo(?:nth)?\s+)?(yearly|annually|annual)\b", after):
        return True
    if re.match(r"(?i)\s*(?:/\s*mo(?:nth)?\s+)?(?:when\s+)?billed\s+(yearly|annually|annual)\b", after):
        return True
    if re.search(r"(?i)\b(annual|yearly|annually)\s*$", before):
        return True
    if re.match(r"(?i)\s+and\b", after):
        clause = re.split(r"[;.]", after, maxsplit=1)[0]
        outside = re.sub(r"\([^)]*\)", "", clause)
        if re.search(r"(?i)billed\s+(yearly|annually|annual)", outside):
            return True
    prior = text[max(0, match.start() - 36) : match.start()]
    if re.search(r"(?i)(yearly|annual|annually|/yr|/year)\s*\(?\s*$", prior):
        return True
    return False


def _norm_price(price):
    price = str(price or "").replace(",", "")
    if re.fullmatch(r"\d+\.0+", price):
        return price.split(".", 1)[0]
    return price


def _span_bounds(text, start, separators):
    def separator(index):
        char = text[index]
        if char in separators:
            return True
        if char != "." or "." not in separators:
            return False
        before = text[index - 1] if index else ""
        after = text[index + 1] if index + 1 < len(text) else ""
        return not (before.isdigit() and after.isdigit())

    left = 0
    for index in range(start - 1, -1, -1):
        if separator(index):
            left = index + 1
            break
    right = len(text)
    for index in range(start, len(text)):
        if separator(index):
            right = index
            break
    return left, right


def _optional_addon(text, start):
    """True for add-on, extra-seat, extra-member, and storage add-on prices."""
    left, right = _span_bounds(text, start, ".;,")
    if ADDON_CLAUSE_RE.search(text[left:right]):
        return True
    sent_left, sent_right = _span_bounds(text, start, ".;")
    sentence = text[sent_left:sent_right]
    addon_at = re.search(r"(?i)\badd-?ons?\b", sentence)
    return bool(addon_at and start >= sent_left + addon_at.start())


def _prefer_monthly_offer(offer):
    item = deepcopy(offer)
    desc = str(item.get("description") or "")
    price = str(item.get("price") or "").strip()
    match = YEARLY_MONTHLY_OFFER_RE.search(desc)
    if match and price == match.group(1).replace(",", ""):
        item["price"] = match.group(2).replace(",", "")
    return item


def plan_prices(text):
    """USD subscription/plan prices, excluding credits, trials, and fee notes.

    When both a standard monthly price and an annual-billed monthly equivalent
    are present, only the standard monthly prices are returned.
    """
    monthly = []
    annual = []
    addon = []
    annual_clause = {}
    blob = text or ""
    zero = {"0", "0.0", "0.00"}

    def clause_of(start):
        def separator(index):
            char = blob[index]
            if char in ";,":
                return True
            if char != ".":
                return False
            before = blob[index - 1] if index else ""
            after = blob[index + 1] if index + 1 < len(blob) else ""
            return not (before.isdigit() and after.isdigit())

        left = 0
        for index in range(start - 1, -1, -1):
            if separator(index):
                left = index + 1
                break
        right = len(blob)
        for index in range(start, len(blob)):
            if separator(index):
                right = index
                break
        return blob[left:right]

    def add(price, match, force_monthly=False):
        window = _window(blob, match.start(), match.end(), 36).lower()
        if "until" in window and price in {"0", "0.0"}:
            return
        if price in zero and _zero_is_fee_trial_or_credit(window):
            return
        if _optional_addon(blob, match.start()):
            if price not in addon:
                addon.append(price)
            return
        if force_monthly or not _annual_equivalent(blob, match):
            if price not in monthly:
                monthly.append(price)
            return
        if price not in annual:
            annual.append(price)
        annual_clause[price] = clause_of(match.start())

    for match in PLAN_PRICE_RE.finditer(blob):
        amount = re.search(AMOUNT, match.group(0))
        probe = _Span(match.start() + amount.start(), match.start() + amount.end()) if amount else match
        if _is_credit_amount(blob, probe):
            continue
        add(_norm_price(match.group(1)), match)
    for match in MONTHLY_PREFIX_RE.finditer(blob):
        add(_norm_price(match.group(1)), match, force_monthly=True)
    for match in PAREN_MONTHLY_RE.finditer(blob):
        if re.search(r"(?i)yearly|annually|annual", match.group(1)):
            continue
        for amount in re.finditer(rf"(?:(?:US)?\$|USD\s*)\s*{AMOUNT}", match.group(1)):
            add(_norm_price(amount.group(1)), _Span(match.start(1) + amount.start(), match.start(1) + amount.end()), force_monthly=True)

    paid_monthly = [p for p in monthly if p not in zero]
    paid_annual = [p for p in annual if p not in zero]
    if paid_monthly:
        # Keep a yearly-only plan price. Drop it only when the same clause
        # also states the standard monthly rate.
        kept_annual = []
        for price in paid_annual:
            clause = annual_clause.get(price, "")
            if re.search(r"(?i)(?:^|\b)or\b", clause) and paid_monthly:
                continue
            if re.search(r"(?i)billed\s+monthly|\bmonthly path\b", clause):
                continue
            if any(
                other != price and re.search(rf"(?<![\d.]){re.escape(other)}(?![\d.])", clause)
                for other in paid_monthly
            ):
                continue
            kept_annual.append(price)
        chosen = paid_monthly + kept_annual
    else:
        chosen = paid_annual
    if not chosen and addon:
        chosen = [p for p in addon if p not in zero]
    if any(p in zero for p in monthly + annual):
        chosen = ["0"] + chosen
    chosen.sort(key=lambda value: float(value))
    return chosen


def _make_offer(tool, about, price, availability):
    pricing, detail, _blob = _pricing_blob(tool)
    offer = {
        "@type": "Offer",
        "price": price,
        "priceCurrency": "USD",
        "availability": availability,
        "description": detail or pricing,
    }
    url = str((about or {}).get("url") or tool.get("website") or tool.get("url") or "")
    if url.startswith("http"):
        offer["url"] = url
    return offer


def truthful_offers(tool, about=None):
    """Return Offer objects built only from existing listing or schema fields."""
    availability = _availability(tool)
    existing = _offer_list((about or {}).get("offers"))
    priced = [o for o in existing if str(o.get("price", "")).strip() != ""]
    kept = [_prefer_monthly_offer(o) for o in priced if not offer_is_trial(o)]
    if kept:
        return _with_availability(kept, availability)

    pricing, detail, blob = _pricing_blob(tool)
    if pricing.lower() in SKIP_PRICE and (not detail or detail.lower() in SKIP_PRICE):
        return []
    if NON_USD_RE.search(blob) and not plan_prices(detail or blob):
        return []

    offers = []
    if genuinely_free(tool):
        offers.append(_make_offer(tool, about, "0", availability))

    plans = [p for p in plan_prices(detail or blob) if p not in {"0", "0.0", "0.00"}]
    usage_like = pricing.lower() in {"usage-based", "usage based"} or bool(
        re.search(r"(?i)pay[- ]as[- ]you[- ]go|usage-based|per (call|request|build|generation)", blob)
    )
    if plans:
        offers.append(_make_offer(tool, about, plans[0], availability))
    elif not offers and not usage_like:
        # A lone dollar amount is usable only when it is a real plan price,
        # never a credit, trial allotment, or uncollected-fee note.
        for match in PRICE_RE.finditer(detail or blob):
            price = match.group(1).replace(",", "")
            if price in {"0", "0.0", "0.00"}:
                continue
            if _is_credit_amount(detail or blob, match):
                continue
            window = _window(detail or blob, match.start(), match.end(), 36).lower()
            if "until" in window or "trial" in window:
                continue
            offers.append(_make_offer(tool, about, price, availability))
            break
    return offers


def product_image(slug, html=""):
    og = re.search(r'<meta property="og:image" content="([^"]+)"', html or "")
    if og:
        return og.group(1).split("?", 1)[0]
    og_path = f"og/tools/{slug}.png"
    if os.path.exists(og_path):
        return B + og_path
    return B + f"assets/logos/{slug}.png"


def product_node(tool, about=None, html="", page_url=None):
    slug = tool["slug"]
    page_url = page_url or f"{B}tools/{slug}.html"
    about = about or {}
    node = {
        "@type": "Product",
        "@id": page_url + "#product",
        "name": schema_text(tool.get("name") or about.get("name")),
        "description": schema_text(about.get("description") or tool.get("description")),
        "image": product_image(slug, html),
        "url": page_url,
        "mainEntityOfPage": page_url,
    }
    maker = str(about.get("url") or tool.get("website") or tool.get("url") or "")
    if maker.startswith("http"):
        node["sameAs"] = maker
    offers = truthful_offers(tool, about)
    if offers:
        node["offers"] = offers[0] if len(offers) == 1 else offers
    free_plan = bool(offers) and any(offer_is_free_plan(o) for o in offers)
    if genuinely_free(tool) or free_plan:
        node["isAccessibleForFree"] = True
    else:
        node["isAccessibleForFree"] = False
    return node


def article_node(headline, description, url, date_published, date_modified, image=None):
    node = {
        "@type": "Article",
        "headline": schema_text(headline)[:110],
        "description": schema_text(description),
        "url": url,
        "mainEntityOfPage": url,
        "datePublished": date_published,
        "dateModified": date_modified or date_published,
        "author": dict(ORG),
        "publisher": deepcopy(ORG_PUBLISHER),
    }
    if image:
        node["image"] = image.split("?", 1)[0]
    return node


def item_list_node(name, items):
    elements = []
    for i, item in enumerate(items, 1):
        elements.append(
            {
                "@type": "ListItem",
                "position": i,
                "url": item["url"],
                "name": schema_text(item["name"]),
            }
        )
    return {
        "@type": "ItemList",
        "name": schema_text(name),
        "numberOfItems": len(elements),
        "itemListElement": elements,
    }


def _graph_nodes(data):
    if isinstance(data, dict) and isinstance(data.get("@graph"), list):
        return data["@graph"]
    return None


def _has_type(nodes, type_name):
    for node in nodes:
        if not isinstance(node, dict):
            continue
        current = node.get("@type")
        if current == type_name or (isinstance(current, list) and type_name in current):
            return True
    return False


def _about(nodes):
    for node in nodes:
        if isinstance(node, dict) and node.get("@type") == "WebPage" and isinstance(node.get("about"), dict):
            return node["about"]
    return {}


def _page_dates(html, fallback_published, fallback_modified):
    published = fallback_published
    modified = fallback_modified
    added = re.search(r'"Added":?\s*"?(\d{4}-\d{2}-\d{2})', html)
    if not added:
        added = re.search(r"<dt>Added</dt><dd>(\d{4}-\d{2}-\d{2})</dd>", html)
    if added:
        published = added.group(1)
    modified_m = re.search(r'"dateModified":\s*"(\d{4}-\d{2}-\d{2})"', html)
    if modified_m:
        modified = modified_m.group(1)
    updated = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})"', html)
    if updated:
        modified = modified or updated.group(1)
        published = published or updated.group(1)
    published = published or modified
    modified = modified or published
    return published, modified


def _headline_from_html(html, fallback):
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    if h1:
        text = schema_text(re.sub(r"<[^>]+>", " ", h1.group(1)))
        if text:
            return text
    title = re.search(r"<title>(.*?)</title>", html, re.S)
    if title:
        return schema_text(title.group(1)).replace(" · AgentScout", "")
    return fallback


def _description_from_html(html, fallback=""):
    meta = re.search(r'<meta name="description" content="([^"]*)"', html)
    if meta:
        return schema_text(meta.group(1))
    return schema_text(fallback)


def _image_from_html(html, fallback=None):
    og = re.search(r'<meta property="og:image" content="([^"]+)"', html)
    if og:
        return og.group(1).split("?", 1)[0]
    return fallback


def related_item_list(html, page_name):
    items = []
    seen = set()
    for slug, name in re.findall(
        r'<a class="card" href="([a-z0-9-]+)\.html">.*?<h3[^>]*>(.*?)</h3>',
        html,
        flags=re.S,
    ):
        if slug in seen:
            continue
        seen.add(slug)
        items.append({"url": f"{B}tools/{slug}.html", "name": schema_text(re.sub(r"<[^>]+>", "", name))})
    if not items:
        return None
    return item_list_node(f"{page_name} alternatives", items)


def ensure_tool_graph(data, tool, html=""):
    nodes = _graph_nodes(data)
    if nodes is None:
        return data, False
    changed = False
    about = _about(nodes)
    fresh = product_node(tool, about, html)
    replaced = False
    for i, node in enumerate(nodes):
        if isinstance(node, dict) and node.get("@type") == "Product":
            if node != fresh:
                nodes[i] = fresh
                changed = True
            replaced = True
            break
    if not replaced:
        nodes.append(fresh)
        changed = True
    if "<h2" in html and re.search(r"<h2[^>]*>What is ", html) and not _has_type(nodes, "Article"):
        published, modified = _page_dates(html, tool.get("added"), tool.get("verified"))
        if published:
            nodes.append(
                article_node(
                    tool.get("name") or _headline_from_html(html, tool["slug"]),
                    about.get("description") or tool.get("description") or _description_from_html(html),
                    f"{B}tools/{tool['slug']}.html",
                    published,
                    modified,
                    product_image(tool["slug"], html),
                )
            )
            changed = True
    if tool.get("slug") == "aniq-ui-template-catalogue" and not _has_type(nodes, "ItemList"):
        listing = related_item_list(html, tool.get("name") or "Aniq-UI template catalogue")
        if listing:
            nodes.append(listing)
            changed = True
    return data, changed


def task_dates(items, html=""):
    added = [str(x.get("added") or "")[:10] for x in items or [] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x.get("added") or "")[:10])]
    verified = [str(x.get("verified") or "")[:10] for x in items or [] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x.get("verified") or "")[:10])]
    published = min(added) if added else None
    modified = max(verified or added) if (verified or added) else None
    published, modified = _page_dates(html, published, modified)
    return published, modified


def ensure_task_graph(data, html, canon, items=None, date_published=None, date_modified=None):
    nodes = _graph_nodes(data)
    if nodes is None:
        return data, False
    collection = next((n for n in nodes if isinstance(n, dict) and n.get("@type") == "CollectionPage"), {})
    published, modified = task_dates(items, html)
    published = date_published or published or collection.get("dateModified")
    modified = date_modified or modified or collection.get("dateModified") or published
    if _has_type(nodes, "Article"):
        return data, False
    if not published:
        return data, False
    nodes.append(
        article_node(
            collection.get("name") or _headline_from_html(html, canon),
            collection.get("description") or _description_from_html(html),
            canon,
            published,
            modified or published,
            _image_from_html(html, B + "og.png"),
        )
    )
    return data, True


def patch_html_graph(html, mutator):
    changed = False

    def repl(match):
        nonlocal changed
        raw = match.group(1)
        try:
            data = json.loads(raw)
        except Exception:
            return match.group(0)
        if not isinstance(data, dict) or "@graph" not in data:
            return match.group(0)
        new_data, did = mutator(data)
        if not did:
            return match.group(0)
        changed = True
        return ld_script(new_data)

    out = LD_RE.sub(repl, html)
    return out, changed


def apply_tool_page(html, tool):
    def mutate(data):
        return ensure_tool_graph(data, tool, html)

    return patch_html_graph(html, mutate)


def apply_task_page(html, canon, items=None):
    def mutate(data):
        return ensure_task_graph(data, html, canon, items)

    return patch_html_graph(html, mutate)


def apply_guide_article(html, headline, description, url, date_published, date_modified, image=None):
    def mutate(data):
        nodes = _graph_nodes(data)
        if nodes is None or _has_type(nodes, "Article"):
            return data, False
        nodes.append(article_node(headline, description, url, date_published, date_modified, image or _image_from_html(html)))
        return data, True

    return patch_html_graph(html, mutate)
