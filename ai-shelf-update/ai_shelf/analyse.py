"""Combine raw answers into one report: metrics, opportunities and audit results."""

from __future__ import annotations

import json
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


def build_report(raw: list[dict], cfg: Config, schema_audit: list[dict] | None = None) -> dict:
    extracted = [extract_record(r, cfg.brands) for r in raw]
    metrics = compute_metrics(extracted, cfg)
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
    }


def _examples(raw: list[dict], extracted: list[dict], cfg: Config, k: int = 6) -> list[dict]:
    """A few answers where competitors appeared but the target did not, spread across markets."""
    out, used_markets, used_intents = [], set(), set()
    candidates = []
    for r, e in zip(raw, extracted):
        if r.get("error") or r["branded"]:
            continue
        names = [m["brand"] for m in e["mentions"]]
        if cfg.target.name not in names and names:
            candidates.append((r, e, names))
    for r, e, names in candidates:
        if r["market"] in used_markets or r["intent"] in used_intents:
            continue
        used_markets.add(r["market"])
        used_intents.add(r["intent"])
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
