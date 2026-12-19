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
            "tone": {t: tones.get(t, 0) for t in ("positive", "mixed", "neutral", "negative")},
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


def perception(records: list[dict], cfg: Config, display: dict | None = None) -> dict:
    """Tone of answers to questions about the target brand ("Is X worth the money?"),
    read over the whole answer, plus which competitors are offered as alternatives."""
    competitors = [b.name for b in cfg.competitors]
    display = display or {}
    tones, pos, neg, by_ai = Counter(), Counter(), Counter(), []
    per_provider = Counter(r["provider"] for r in records if r.get("perception_tone"))
    seen = Counter()
    for r in records:
        pt = r.get("perception_tone")
        if not pt:
            continue
        tones[pt["tone"]] += 1
        pos.update(pt["positive_terms"])
        neg.update(pt["negative_terms"])
        seen[r["provider"]] += 1
        name = display.get(r["provider"], r["provider"])
        if per_provider[r["provider"]] > 1:
            name += f" · run {seen[r['provider']]}"
        by_ai.append({
            "provider": name,
            "market": r["market"],
            "tone": pt["tone"],
            "positive_terms": sorted(set(pt["positive_terms"])),
            "negative_terms": sorted(set(pt["negative_terms"])),
            "net": len(pt["positive_terms"]) - len(pt["negative_terms"]),
        })
    alt_records = [r for r in records if r["intent"] == "alternatives"]
    alt = Counter()
    for r in alt_records:
        for m in r["mentions"]:
            if m["brand"] in competitors:
                alt[m["brand"]] += 1
    return {
        "responses": sum(tones.values()),
        "tone": {t: tones.get(t, 0) for t in ("positive", "mixed", "neutral", "negative")},
        "by_ai": by_ai,
        "top_positive_terms": pos.most_common(10),
        "top_negative_terms": neg.most_common(10),
        "named_as_alternatives": [
            {"brand": b, "rate": _pct(c, len(alt_records))} for b, c in alt.most_common()
        ],
        "alternatives_responses": len(alt_records),
    }


def citations_by_provider(records: list[dict], display: dict, top: int = 15) -> dict:
    """Which websites each AI cites (all answers, branded and unbranded)."""
    providers = sorted({r["provider"] for r in records})
    per = {}
    overall = Counter()
    for p in providers:
        recs = [r for r in records if r["provider"] == p]
        c = Counter(d for r in recs for d in set(r["cited_domains"]))
        overall.update(c)
        per[p] = {
            "name": display.get(p, p),
            "answers": len(recs),
            "answers_with_sources": sum(1 for r in recs if r["cited_domains"]),
            "distinct_domains": len(c),
            "domains": dict(c),
        }
    return {"providers": per, "top_domains": [d for d, _ in overall.most_common(top)]}


def share_of_voice_by_provider(records: list[dict], brand_names: list[str], target: str, k: int = 4) -> dict:
    """Each AI's brand mentions split by brand: target + the k most-mentioned competitors + Other."""
    overall = Counter(m["brand"] for r in records for m in r["mentions"])
    top = [b for b, _ in overall.most_common() if b != target][:k]
    out = {}
    for p in sorted({r["provider"] for r in records}):
        c = Counter(m["brand"] for r in records if r["provider"] == p for m in r["mentions"])
        total = sum(c.values())
        shares = {b: _pct(c.get(b, 0), total) for b in [target, *top]}
        shares["Other"] = round(max(0.0, 100.0 - sum(shares.values())), 1) if total else 0.0
        out[p] = {"mentions": total, "shares": shares}
    return {"brands": [target, *top, "Other"], "by_provider": out}


def compute_metrics(records: list[dict], cfg: Config, display: dict | None = None) -> dict:
    display = display or {}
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
        "perception": perception(branded, cfg, display),
        "citations_by_provider": citations_by_provider(valid, display),
        "sov_by_provider": share_of_voice_by_provider(headline, brand_names, cfg.target.name),
        "counts": {
            "records": len(records),
            "errors": len(records) - len(valid),
            "headline_responses": len(headline),
            "branded_responses": len(branded),
        },
    }
