"""Turn visibility gaps into a prioritised list of opportunities.

Each (market x intent) cluster is scored:

    score = gap_pp x (demand / 5) x intent_value

- gap_pp: how many percentage points the target trails the most-mentioned competitor
- demand: 1-5 demand score (from the prompt or settings.yaml; ideally real search volume)
- intent_value: how commercially valuable the intent is (settings.yaml)

The recommended actions are rule-based and explain *why* each one is suggested.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from .config import Config

INTENT_ACTIONS = {
    "category_discovery": "Deepen local-language category and product content; get products into the 'best brands' round-ups AI cites.",
    "best_of": "Publish proof of quality (materials, construction, durability) and earn placement in independent reviews.",
    "gifting": "Build local-language, price-banded gift guides and pitch gift-guide publishers before key gifting dates.",
    "occasion": "Publish occasion and style guides (weddings, events) with shoppable looks in the local language.",
    "sustainability": "Document materials, certifications and commitments clearly on-site; AI repeats what is specific and verifiable.",
    "alternatives": "Strengthen brand-entity signals (about pages, structured data, consistent descriptions) so AI places the brand in the right peer set.",
    "perception": "Answer the concerns AI raises (e.g. price/value) with clear on-site content and third-party reviews.",
}


def _mentions(rec: dict) -> set[str]:
    return {m["brand"] for m in rec["mentions"]}


def score_opportunities(records: list[dict], cfg: Config, schema_audit: list[dict] | None = None) -> list[dict]:
    target = cfg.target.name
    competitors = [b.name for b in cfg.competitors]
    values = cfg.settings.get("intent_value", {})
    min_gap = float(cfg.settings.get("min_gap_pp", 10))

    valid = [r for r in records if not r.get("error")]
    if cfg.settings.get("headline_on_unbranded_only", True):
        valid = [r for r in valid if not r["branded"]]

    clusters = defaultdict(list)
    for r in valid:
        clusters[(r["market"], r["intent"])].append(r)

    out = []
    for (market, intent), recs in clusters.items():
        n = len(recs)
        t_rate = 100.0 * sum(1 for r in recs if target in _mentions(r)) / n
        comp_rates = {c: 100.0 * sum(1 for r in recs if c in _mentions(r)) / n for c in competitors}
        leader, leader_rate = max(comp_rates.items(), key=lambda kv: kv[1]) if comp_rates else (None, 0.0)
        gap = leader_rate - t_rate
        if gap < min_gap:
            continue
        demand = sum(r.get("demand") or 3 for r in recs) / n
        value = float(values.get(intent, 1.0))
        score = gap * (demand / 5.0) * value

        # Sources cited in answers where a competitor appeared but the target did not
        lost = [r for r in recs if target not in _mentions(r) and _mentions(r) & set(competitors)]
        dom = Counter(d for r in lost for d in set(r["cited_domains"]))
        own = {d for b in cfg.brands for d in b.domains}
        publishers = [d for d, _ in dom.most_common(10) if not any(d == o or d.endswith("." + o) for o in own)][:4]

        lang = cfg.markets.get(market, {}).get("language", "en")
        actions = [INTENT_ACTIONS.get(intent, "Improve content for this intent.")]
        if publishers:
            actions.append("Win citations from: " + ", ".join(publishers) + ".")
        if not lang.lower().startswith("en"):
            actions.append(f"Check {lang} content depth and hreflang coverage.")

        out.append({
            "market": market,
            "market_label": cfg.markets.get(market, {}).get("label", market),
            "intent": intent,
            "intent_label": cfg.intents.get(intent, intent),
            "responses": n,
            "target_rate": round(t_rate, 1),
            "leader": leader,
            "leader_rate": round(leader_rate, 1),
            "gap_pp": round(gap, 1),
            "demand": round(demand, 1),
            "intent_value": value,
            "score": round(score, 1),
            "language": lang,
            "action": actions[0],
            "publishers_when_lost": publishers,
            "local_language": not lang.lower().startswith("en"),
            "actions": actions,
        })
    out.sort(key=lambda x: x["score"], reverse=True)
    for i, o in enumerate(out, start=1):
        o["rank"] = i
    return out


def cross_cutting(opps: list[dict], cfg: Config, schema_audit: list[dict] | None) -> list[str]:
    """Fixes that apply across many opportunities, listed once instead of on every row."""
    out = []
    weak = _weak_schema_fields(schema_audit or [], cfg.target.name)
    if weak:
        out.append("Product structured data: fields missing on most audited product pages: "
                   + ", ".join(weak) + ". These feed AI shopping answers in every market.")
    target_pages = [p for p in (schema_audit or []) if p.get("brand") == cfg.target.name and p.get("status") == "ok"]
    if target_pages and min(p.get("hreflang_count", 0) for p in target_pages) == 0:
        out.append("hreflang: some audited pages have no hreflang links, so search engines and AI may not "
                   "find the right local version.")
    local = sorted({o["market_label"] for o in opps if o.get("local_language")})
    if local:
        out.append("Local-language depth: gaps cluster in " + ", ".join(local)
                   + ". Review translated vs. locally written content in these markets.")
    pubs = Counter(d for o in opps for d in o.get("publishers_when_lost", []))
    if pubs:
        out.append("Recurring sources when competitors win: "
                   + ", ".join(d for d, _ in pubs.most_common(5)) + ".")
    return out


def _weak_schema_fields(audit: list[dict], target: str) -> list[str]:
    """Product fields missing on at least half of the target's audited pages."""
    pages = [p for p in audit if p.get("brand") == target and p.get("status") == "ok"]
    if not pages:
        return []
    missing = Counter(f for p in pages for f in p.get("missing_fields", []))
    return [f for f, c in missing.most_common() if c >= len(pages) / 2]
