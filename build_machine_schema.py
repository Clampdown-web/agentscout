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
PRICE_RE = re.compile(r"\$\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)")
FREE_PRICING = re.compile(
    r"(?i)^(open(\s|-)?source|open(\s|-)?weights|open(\s|-)?standard|free\b|source-available)"
)
SKIP_PRICE = {"", "see site", "unknown", "not verified", "n/a", "none"}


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


def truthful_offers(tool, about=None):
    """Return Offer objects built only from existing listing or schema fields."""
    availability = _availability(tool)
    existing = _offer_list((about or {}).get("offers"))
    priced = [o for o in existing if str(o.get("price", "")).strip() != ""]
    if priced:
        return _with_availability(priced, availability)

    pricing = str(tool.get("pricing") or "").strip()
    detail = str(tool.get("pricing_detail") or pricing).strip()
    blob = (pricing + " " + detail).strip()
    if pricing.lower() in SKIP_PRICE and detail.lower() in SKIP_PRICE:
        return []

    if FREE_PRICING.search(pricing) or FREE_PRICING.search(detail) or pricing.lower() in {
        "free",
        "freemium",
        "open source",
        "open source + cloud",
        "open weights",
        "open standard",
        "source-available",
        "source-available + cloud",
    }:
        offer = {
            "@type": "Offer",
            "price": "0",
            "priceCurrency": "USD",
            "availability": availability,
            "description": detail or pricing,
        }
        url = str((about or {}).get("url") or tool.get("website") or tool.get("url") or "")
        if url.startswith("http"):
            offer["url"] = url
        return [offer]

    match = PRICE_RE.search(blob)
    if match:
        offer = {
            "@type": "Offer",
            "price": match.group(1).replace(",", ""),
            "priceCurrency": "USD",
            "availability": availability,
            "description": detail or pricing,
        }
        url = str((about or {}).get("url") or tool.get("website") or tool.get("url") or "")
        if url.startswith("http"):
            offer["url"] = url
        return [offer]
    return []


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
    if about.get("isAccessibleForFree") is True or (
        offers and all(str(o.get("price")) == "0" for o in offers)
    ):
        node["isAccessibleForFree"] = True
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
    if not _has_type(nodes, "Product"):
        nodes.append(product_node(tool, about, html))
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
