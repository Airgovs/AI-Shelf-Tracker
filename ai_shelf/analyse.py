"""Combine raw answers into one report: metrics, opportunities and audit results."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .extract import extract_record
from .metrics import compute_metrics
from .opportunities import cross_cutting, score_opportunities
from .providers import DISPLAY_NAMES


def load_jsonl(paths: list[Path]) -> list[dict]:
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            rows.extend(json.loads(line) for line in fh if line.strip())
    return rows


def build_history(all_raw: list[dict], cfg: Config, k: int = 3) -> dict:
    """Mention rate per collection date across every saved run, for the trend chart.

    Only the latest run saved on each date counts, and identical answers are counted once.
    """
    import hashlib

    # On each date keep only the latest saved run: re-importing paste sheets the same
    # day replaces that day's earlier import instead of adding to it.
    latest = {}
    for r in all_raw:
        d = (r.get("timestamp") or "")[:10]
        latest[d] = max(latest.get(d, ""), r.get("run_id") or "")
    all_raw = [r for r in all_raw if (r.get("run_id") or "") == latest[(r.get("timestamp") or "")[:10]]]
    seen, rows = set(), []
    for r in sorted(all_raw, key=lambda x: x.get("timestamp") or ""):
        if r.get("error") or r.get("is_sample") or r.get("branded"):
            continue
        key = (r["provider"], r["prompt_id"],
               hashlib.sha1((r.get("response_text") or "").encode()).hexdigest())
        if key in seen:
            continue
        seen.add(key)
        rows.append(r)
    by_date: dict[str, list[dict]] = {}
    for r in rows:
        by_date.setdefault((r.get("timestamp") or "")[:10], []).append(r)
    dates = sorted(d for d in by_date if d)
    extracted = {d: [extract_record(r, cfg.brands) for r in by_date[d]] for d in dates}
    overall = Counter(m["brand"] for d in dates for e in extracted[d] for m in e["mentions"])
    brands = [cfg.target.name] + [b for b, _ in overall.most_common() if b != cfg.target.name][:k]
    series = {b: [] for b in brands}
    for d in dates:
        recs = extracted[d]
        for b in brands:
            hit = sum(1 for e in recs if any(m["brand"] == b for m in e["mentions"]))
            series[b].append(round(100.0 * hit / len(recs), 1) if recs else None)
    return {"dates": dates, "n": [len(extracted[d]) for d in dates], "series": series}


def build_report(raw: list[dict], cfg: Config, schema_audit: list[dict] | None = None,
                 history: dict | None = None) -> dict:
    extracted = [extract_record(r, cfg.brands) for r in raw]
    metrics = compute_metrics(extracted, cfg, DISPLAY_NAMES)
    opportunities = score_opportunities(extracted, cfg, schema_audit)
    providers = sorted({r["provider"] for r in raw})
    models = sorted({f"{r['provider']}: {r['model']}" for r in raw})
    timestamps = sorted(r["timestamp"] for r in raw if r.get("timestamp"))
    is_sample = any(r.get("is_sample") for r in raw)

    return {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "is_sample": is_sample,
            "capture": "manual" if any(r.get("capture") == "manual" for r in raw) else "api",
            "runs": sorted({r["run_id"] for r in raw}),
            "first_answer": timestamps[0] if timestamps else None,
            "last_answer": timestamps[-1] if timestamps else None,
            "models": models,
            "prompts": len({r["prompt_id"] for r in raw}),
            "headline_on_unbranded_only": cfg.settings.get("headline_on_unbranded_only", True),
        },
        "target": cfg.target.name,
        "competitors": [b.name for b in cfg.competitors],
        "markets": {k: v.get("label", k) for k, v in cfg.markets.items()},
        "regions": {k: v.get("region", "") for k, v in cfg.markets.items()},
        "intents": cfg.intents,
        "providers": {p: DISPLAY_NAMES.get(p, p) for p in providers},
        **metrics,
        "opportunities": opportunities,
        "cross_cutting": cross_cutting(opportunities, cfg, schema_audit),
        "schema_audit": schema_audit or [],
        "examples": _examples(raw, extracted, cfg),
        "history": history or build_history(raw, cfg),
    }


def _examples(raw: list[dict], extracted: list[dict], cfg: Config, k: int = 6) -> list[dict]:
    """A few answers where competitors appeared but the target did not, spread across markets."""
    out, used = [], set()
    candidates = []
    for r, e in zip(raw, extracted):
        if r.get("error") or r["branded"]:
            continue
        names = [m["brand"] for m in e["mentions"]]
        if cfg.target.name not in names and names:
            candidates.append((r, e, names))
    for r, e, names in candidates:
        key = (r["market"], r["intent"])
        if key in used:
            continue
        used.add(key)
        out.append({
            "provider": DISPLAY_NAMES.get(r["provider"], r["provider"]),
            "market": r["market"], "intent": r["intent"], "prompt": r["prompt"],
            "brands_named": names[:6], "cited": e["cited_domains"][:4],
        })
        if len(out) >= k:
            break
    return out


def save_report(report: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    return path
