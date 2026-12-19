"""Structured-data audit of product pages.

AI shopping answers lean on structured product data (schema.org Product, offers,
reviews) and on clear page signals. This audit checks which of those signals each
page provides, so visibility gaps can be traced back to fixable causes.

Polite by design: checks robots.txt, identifies itself, waits between requests,
and only fetches the pages you list in config/audit_urls.yaml.
"""

from __future__ import annotations

import json
import time
from urllib import robotparser
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

PRODUCT_FIELDS = [
    "name", "image", "description", "brand", "identifier",
    "price", "currency", "availability", "aggregateRating", "review", "color", "material",
]


def _types(node: dict) -> list[str]:
    t = node.get("@type", [])
    return [t] if isinstance(t, str) else list(t or [])


def _walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def _first(value):
    if isinstance(value, list):
        return value[0] if value else None
    return value


def product_nodes(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    nodes = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or tag.get_text() or "")
        except (json.JSONDecodeError, TypeError):
            continue
        for node in _walk(data):
            if any(t in ("Product", "ProductGroup") for t in _types(node)):
                nodes.append(node)
    return nodes


def check_product(node: dict) -> dict[str, bool]:
    offers = node.get("offers")
    variants = node.get("hasVariant") or []
    if not offers and variants:
        offers = _first(variants).get("offers") if isinstance(_first(variants), dict) else None
    offer = _first(offers) if offers else None
    offer = offer if isinstance(offer, dict) else {}
    if offer.get("@type") == "AggregateOffer" and isinstance(offer.get("offers"), list) and offer["offers"]:
        inner = offer["offers"][0]
    else:
        inner = offer
    identifiers = ("sku", "gtin", "gtin8", "gtin12", "gtin13", "gtin14", "mpn", "productGroupID")
    return {
        "name": bool(node.get("name")),
        "image": bool(node.get("image")),
        "description": bool(node.get("description")),
        "brand": bool(node.get("brand")),
        "identifier": any(node.get(k) for k in identifiers),
        "price": bool(offer.get("price") or offer.get("lowPrice") or inner.get("price")),
        "currency": bool(offer.get("priceCurrency") or inner.get("priceCurrency")),
        "availability": bool(offer.get("availability") or inner.get("availability")),
        "aggregateRating": bool(node.get("aggregateRating")),
        "review": bool(node.get("review")),
        "color": bool(node.get("color")) or any(isinstance(v, dict) and v.get("color") for v in variants),
        "material": bool(node.get("material")),
    }


def page_signals(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    hreflangs = soup.find_all("link", rel="alternate", hreflang=True)
    desc = soup.find("meta", attrs={"name": "description"})
    return {
        "title": (soup.title.string or "").strip()[:120] if soup.title and soup.title.string else "",
        "meta_description": bool(desc and desc.get("content")),
        "canonical": bool(soup.find("link", rel="canonical")),
        "hreflang_count": len(hreflangs),
        "og_tags": bool(soup.find("meta", property="og:title")),
        "microdata_product": bool(soup.find(attrs={"itemtype": lambda v: v and "schema.org/Product" in v})),
    }


def analyse_html(html: str) -> dict:
    nodes = product_nodes(html)
    signals = page_signals(html)
    if nodes:
        # Use the most complete Product node on the page
        checks = max((check_product(n) for n in nodes), key=lambda c: sum(c.values()))
    else:
        checks = {f: False for f in PRODUCT_FIELDS}
    present = [f for f in PRODUCT_FIELDS if checks[f]]
    return {
        "product_schema": bool(nodes),
        "fields": checks,
        "missing_fields": [f for f in PRODUCT_FIELDS if not checks[f]],
        "completeness": round(100.0 * len(present) / len(PRODUCT_FIELDS), 1),
        **signals,
    }


_robots_cache: dict[str, robotparser.RobotFileParser | None] = {}


def allowed_by_robots(url: str, user_agent: str, timeout: int) -> bool:
    parts = urlparse(url)
    base = f"{parts.scheme}://{parts.netloc}"
    if base not in _robots_cache:
        rp = robotparser.RobotFileParser()
        try:
            resp = requests.get(base + "/robots.txt", headers={"User-Agent": user_agent}, timeout=timeout)
            if resp.status_code >= 400:
                rp = None  # no robots.txt: allowed
            else:
                rp.parse(resp.text.splitlines())
        except requests.RequestException:
            rp = None
        _robots_cache[base] = rp
    rp = _robots_cache[base]
    return True if rp is None else rp.can_fetch(user_agent, url)


def audit_pages(pages: list[dict], settings: dict) -> list[dict]:
    ua = settings.get("user_agent", "AI-Shelf-Audit/1.0")
    delay = float(settings.get("delay_seconds", 3.0))
    timeout = int(settings.get("timeout_seconds", 20))
    results = []
    for i, page in enumerate(pages, start=1):
        url = page["url"]
        row = {"brand": page.get("brand"), "market": page.get("market"), "url": url}
        if not allowed_by_robots(url, ua, timeout):
            row.update(status="skipped (robots.txt)")
        else:
            try:
                resp = requests.get(url, headers={"User-Agent": ua, "Accept-Language": "en"}, timeout=timeout)
                if resp.status_code == 200:
                    row.update(status="ok", **analyse_html(resp.text))
                else:
                    row.update(status=f"blocked (HTTP {resp.status_code})")
            except requests.RequestException as exc:
                row.update(status=f"error ({type(exc).__name__})")
        print(f"[{i}/{len(pages)}] {row['brand']:<16} {row['status']:<22} {url[:70]}")
        results.append(row)
        time.sleep(delay)
    return results
