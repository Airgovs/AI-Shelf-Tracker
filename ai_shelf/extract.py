"""Turn raw AI answers into structured facts: which brands, in what order,
described how, and which sources were cited."""

from __future__ import annotations

import re
from functools import lru_cache
from urllib.parse import urlparse

from .config import Brand

# Small, transparent descriptor lexicons. They are deliberately simple so anyone can
# read and adjust them; this is tone tagging, not a sentiment model.
POSITIVE = {
    "en": ["timeless", "classic", "high quality", "high-quality", "quality", "iconic", "durable",
           "well-made", "well made", "excellent", "versatile", "elegant", "stylish", "reliable",
           "heritage", "craftsmanship", "luxurious", "sophisticated", "recommend", "worth it",
           "good value", "great value", "best", "hold up well", "solid", "well made", "worth it", "last for years"],
    "fr": ["intemporel", "intemporelle", "qualité", "classique", "élégant", "élégante", "iconique",
           "savoir-faire", "raffiné", "polyvalent"],
    "es": ["atemporal", "calidad", "clásico", "clásica", "elegante", "icónico", "icónica",
           "duradero", "versátil", "recomiendo"],
    "de": ["zeitlos", "qualität", "hochwertig", "klassisch", "elegant", "ikonisch", "langlebig",
           "vielseitig", "empfehlenswert"],
    "it": ["senza tempo", "qualità", "classico", "classica", "elegante", "iconico", "iconica",
           "durevole", "versatile"],
    "pt": ["atemporal", "qualidade", "clássico", "clássica", "elegante", "icônico", "icônica",
           "durável", "versátil"],
}
NEGATIVE = {
    "en": ["overpriced", "not worth", "poor quality", "declined", "inconsistent", "disappointing",
           "quality issues", "counterfeit", "mixed reviews", "shrinks", "fades", "logo-heavy",
           "too expensive", "dated", "paying for the name", "pay for the name", "paying for the brand",
           "paying heavily", "brand premium", "can be beaten", "beaten on", "poor value",
           "expensive for what", "lower quality", "markup", "often no",
           "reflects the brand name", "quality varies", "varies considerably", "expensive compared",
           "does not automatically", "doesn't automatically", "logo premium", "brand tax",
           "paying a lot for", "pays for the logo", "less so at full price", "opinions are mixed",
           "best avoided", "feel lighter", "weak sustainability", "better alternatives"],
    "fr": ["trop cher", "décevant", "décevante", "qualité inégale", "surcoté", "contrefaçon"],
    "es": ["demasiado caro", "decepcionante", "sobrevalorado", "calidad irregular", "falsificaciones"],
    "de": ["überteuert", "enttäuschend", "schwankende qualität", "zu teuer", "fälschungen"],
    "it": ["troppo caro", "deludente", "sopravvalutato", "qualità incostante", "contraffazioni"],
    "pt": ["caro demais", "decepcionante", "superestimado", "qualidade irregular", "falsificações"],
}
ALL_POS = sorted({w for ws in POSITIVE.values() for w in ws}, key=len, reverse=True)
ALL_NEG = sorted({w for ws in NEGATIVE.values() for w in ws}, key=len, reverse=True)

URL_RE = re.compile(r"https?://[^\s\)\]\>\"']+")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n+")
REDIRECT_HOSTS = ("vertexaisearch.cloud.google.com",)


@lru_cache(maxsize=None)
def _alias_pattern(text: str, case_sensitive: bool) -> re.Pattern:
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.compile(r"(?<![\w&])" + re.escape(text) + r"(?![\w])", flags)


def find_brand_positions(text: str, brands: list[Brand]) -> list[dict]:
    """Return brands mentioned in `text`, ordered by first appearance.

    Each item: {"brand", "first_index", "position", "count"}.
    """
    found = []
    for brand in brands:
        first, count = None, 0
        for alias in brand.aliases:
            for m in _alias_pattern(alias.text, alias.case_sensitive).finditer(text):
                count += 1
                if first is None or m.start() < first:
                    first = m.start()
        if first is not None:
            found.append({"brand": brand.name, "first_index": first, "count": count})
    found.sort(key=lambda x: x["first_index"])
    for i, item in enumerate(found, start=1):
        item["position"] = i
    return found


def _contains(term: str, text_lower: str) -> bool:
    return re.search(r"(?<![\w])" + re.escape(term) + r"(?![\w])", text_lower) is not None


def tone_label(pos: int, neg: int) -> str:
    """positive / negative when one side clearly dominates (at least 2 to 1),
    mixed when both appear without a clear winner, neutral when neither appears."""
    if pos == 0 and neg == 0:
        return "neutral"
    if neg == 0 or pos >= 2 * neg:
        return "positive"
    if pos == 0 or neg >= 2 * pos:
        return "negative"
    return "mixed"


def describe_brand(text: str, brand: Brand, whole_answer: bool = False) -> dict:
    """Tag the tone of the sentences that mention a brand (or of the whole answer,
    for questions that are about the brand, where answers often just say "it")."""
    sentences = [s for s in SENTENCE_RE.split(text) if s.strip()]
    pos_terms, neg_terms = [], []
    for s in sentences:
        if not whole_answer and not any(_alias_pattern(a.text, a.case_sensitive).search(s) for a in brand.aliases):
            continue
        low = s.lower()
        for t in ALL_NEG:
            if _contains(t, low):
                neg_terms.append(t)
                low = low.replace(t, " ")  # avoid double counting e.g. "not worth" / "worth it"
        for t in ALL_POS:
            if _contains(t, low):
                pos_terms.append(t)
                low = low.replace(t, " ")
    tone = tone_label(len(set(pos_terms)), len(set(neg_terms)))  # each distinct word counts once
    return {"tone": tone, "positive_terms": pos_terms, "negative_terms": neg_terms}


def domain_of(url: str, title: str = "") -> str:
    host = urlparse(url).netloc.lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    if host in REDIRECT_HOSTS and title and "." in title and " " not in title.strip():
        host = title.strip().lower().removeprefix("www.")
    if host in ("google.com", "google.co.uk") and "ibp=oshop" in url:
        host = "google shopping"
    return host


def extract_citations(record: dict) -> list[str]:
    """Domains cited by the answer: provider citations plus any URLs in the text."""
    domains = []
    for c in record.get("citations") or []:
        domains.append(domain_of(c.get("url", ""), c.get("title", "")))
    for url in URL_RE.findall(record.get("response_text") or ""):
        domains.append(domain_of(url.rstrip(".,;")))
    seen, out = set(), []
    for d in domains:
        if d and d not in seen:
            seen.add(d)
            out.append(d)
    return out


def own_domain_brand(domain: str, brands: list[Brand]) -> str | None:
    for b in brands:
        for d in b.domains:
            if domain == d or domain.endswith("." + d):
                return b.name
    return None


def extract_record(record: dict, brands: list[Brand]) -> dict:
    text = record.get("response_text") or ""
    mentions = find_brand_positions(text, brands)
    by_name = {b.name: b for b in brands}
    for m in mentions:
        m.update(describe_brand(text, by_name[m["brand"]]))
    domains = extract_citations(record)
    target = next((b for b in brands if b.is_target), None)
    perception_tone = None
    if record.get("intent") == "perception" and target is not None:
        perception_tone = describe_brand(text, target, whole_answer=True)
    return {
        **{k: record.get(k) for k in (
            "run_id", "provider", "model", "prompt_id", "market", "language", "region",
            "intent", "branded", "demand", "repeat", "is_sample", "error")},
        "mentions": mentions,
        "cited_domains": domains,
        "own_site_citations": {
            d: own_domain_brand(d, brands) for d in domains if own_domain_brand(d, brands)
        },
        "answer_length": len(text),
        "perception_tone": perception_tone,
    }
