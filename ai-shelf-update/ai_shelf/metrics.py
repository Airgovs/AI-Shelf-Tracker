"""Visibility metrics from extracted answers."""

from __future__ import annotations

from collections import Counter, defaultdict

from .config import Config


def _pct(n: int, d: int) -> float:
    return round(100.0 * n / d, 1) if d else 0.0


def _mentions_by_brand(rec: dict) -> dict[str, dict]:
    return {m["brand"]: m for m in rec["mentions"]}


def brand_summary(records: list[dict], brand_names: list[str]) -> list[dict]:
    n = len(records)
    total_mentions = sum(len(r["mentions"]) for r in records)
    rows = []
    for name in brand_names:
        hits = [_mentions_by_brand(r)[name] for r in records if name in _mentions_by_brand(r)]
        tones = Counter(h["tone"] for h in hits)
        positions = [h["position"] for h in hits]
        rows.append({
            "brand": name,
            "responses": n,
            "mentioned_in": len(hits),
            "mention_rate": _pct(len(hits), n),
            "share_of_voice": _pct(len(hits), total_mentions),
            "first_mention_rate": _pct(sum(1 for p in positions if p == 1), n),
            "top3_rate": _pct(sum(1 for p in positions if p <= 3), n),
            "avg_position": round(sum(positions) / len(positions), 2) if positions else None,
            "tone": {t: tones.get(t, 0) for t in ("positive", "neutral", "negative")},
        })
    return rows


def rate_by(records: list[dict], key: str, brand_names: list[str]) -> dict:
    groups = defaultdict(list)
    for r in records:
        groups[r[key]].append(r)
    out = {}
    for g, recs in groups.items():
        out[g] = {
            "n": len(recs),
            "rates": {
                b: _pct(sum(1 for r in recs if b in _mentions_by_brand(r)), len(recs))
                for b in brand_names
            },
        }
    return out


def citation_summary(records: list[dict], target: str, top: int = 15) -> list[dict]:
    n = len(records)
    counts, with_target, own = Counter(), Counter(), {}
    for r in records:
        mentioned = target in _mentions_by_brand(r)
        for d in set(r["cited_domains"]):
            counts[d] += 1
            if mentioned:
                with_target[d] += 1
        own.update(r.get("own_site_citations") or {})
    rows = []
    for d, c in counts.most_common(top):
        rows.append({
            "domain": d,
            "cited_in": c,
            "cited_rate": _pct(c, n),
            "target_present_rate": _pct(with_target[d], c),
            "own_site_of": own.get(d),
        })
    return rows


def perception(records: list[dict], cfg: Config) -> dict:
    target = cfg.target.name
    competitors = [b.name for b in cfg.competitors]
    tones, pos, neg = Counter(), Counter(), Counter()
    for r in records:
        m = _mentions_by_brand(r).get(target)
        if m:
            tones[m["tone"]] += 1
            pos.update(m["positive_terms"])
            neg.update(m["negative_terms"])
    alt_records = [r for r in records if r["intent"] == "alternatives"]
    alt = Counter()
    for r in alt_records:
        for m in r["mentions"]:
            if m["brand"] in competitors:
                alt[m["brand"]] += 1
    return {
        "responses": len(records),
        "tone": {t: tones.get(t, 0) for t in ("positive", "neutral", "negative")},
        "top_positive_terms": pos.most_common(10),
        "top_negative_terms": neg.most_common(10),
        "named_as_alternatives": [
            {"brand": b, "rate": _pct(c, len(alt_records))} for b, c in alt.most_common()
        ],
        "alternatives_responses": len(alt_records),
    }


def compute_metrics(records: list[dict], cfg: Config) -> dict:
    brand_names = [b.name for b in cfg.brands]
    valid = [r for r in records if not r.get("error")]
    unbranded_only = cfg.settings.get("headline_on_unbranded_only", True)
    headline = [r for r in valid if not r["branded"]] if unbranded_only else valid
    branded = [r for r in valid if r["branded"]]

    return {
        "summary": brand_summary(headline, brand_names),
        "by_market": rate_by(headline, "market", brand_names),
        "by_provider": rate_by(headline, "provider", brand_names),
        "by_intent": rate_by(headline, "intent", brand_names),
        "citations": citation_summary(headline, cfg.target.name),
        "perception": perception(branded, cfg),
        "counts": {
            "records": len(records),
            "errors": len(records) - len(valid),
            "headline_responses": len(headline),
            "branded_responses": len(branded),
        },
    }
