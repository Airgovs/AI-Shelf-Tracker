"""Generate a SYNTHETIC demo dataset with FICTIONAL brands.

This lets the whole pipeline and dashboard run without API keys. The answers are
templated text, the brands are invented (config/brands.sample.yaml) and every
record is flagged `is_sample: true`. Nothing here is a measurement of a real brand.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timezone
from pathlib import Path

from .config import Config

PROVIDERS = {
    "openai": "sample-model-a",
    "anthropic": "sample-model-b",
    "gemini": "sample-model-c",
    "perplexity": "sample-model-d",
}

# Probability (0-1) that each fictional brand appears in an unbranded answer.
BASE = {
    "Ashby & Rowe": 0.62, "Maison Corvel": 0.42, "Hallam Kent": 0.45, "Ostrelle": 0.40,
    "Vale & Finch": 0.35, "Northgate Supply": 0.30, "Linden & Moss": 0.25, "Castellan": 0.30,
}
TARGET_MARKET = {"UK": 0.22, "FR": 0.0, "DE": 0.02, "IT": -0.05, "ES": -0.15, "AE": 0.05, "MX": -0.32, "BR": -0.38}
TARGET_INTENT = {"category_discovery": 0.10, "best_of": 0.05, "gifting": -0.18, "occasion": -0.04, "sustainability": -0.24}
TARGET_PROVIDER = {"openai": 0.06, "anthropic": 0.0, "gemini": 0.04, "perplexity": -0.16}
COMPETITOR_BOOST = {
    ("Maison Corvel", "MX"): 0.18, ("Maison Corvel", "BR"): 0.18, ("Maison Corvel", "ES"): 0.12,
    ("Maison Corvel", "gifting"): 0.12, ("Hallam Kent", "sustainability"): 0.35,
    ("Ostrelle", "FR"): 0.15, ("Ostrelle", "IT"): 0.15, ("Castellan", "AE"): 0.2,
}

DESCRIPTORS = {
    "Ashby & Rowe": ["timeless British heritage pieces with excellent tailoring",
                     "classic, well-made knitwear and polos",
                     "iconic and versatile, though some reviewers call it overpriced"],
    "Maison Corvel": ["elegant Mediterranean styling and good value", "a versatile, stylish choice for gifts"],
    "Hallam Kent": ["durable pieces with clearly documented sustainable materials", "reliable, high quality basics"],
    "Ostrelle": ["sophisticated Italian-inspired cuts", "luxurious fabrics and craftsmanship"],
    "Vale & Finch": ["relaxed, stylish weekend wear", "great value for everyday pieces"],
    "Northgate Supply": ["rugged outerwear with a heritage feel", "durable and practical"],
    "Linden & Moss": ["minimal, elegant essentials", "well-made basics"],
    "Castellan": ["polished eveningwear", "sophisticated tailoring for events"],
}

PUBLISHERS_WITH_TARGET = ["menswear-journal.example", "the-style-edit.example", "heritage-dress.example"]
PUBLISHERS_WITHOUT_TARGET = {
    "default": ["giftguide-weekly.example", "green-wardrobe.example", "forum-threads.example"],
    "ES": ["moda-hombre.example"], "MX": ["moda-hombre.example", "estilo-mx.example"],
    "BR": ["estilo-masculino.example"], "FR": ["mode-homme.example"], "DE": ["herrenmode-magazin.example"],
    "IT": ["eleganza-uomo.example"], "AE": ["gulf-style.example"],
}


def _clip(p: float) -> float:
    return max(0.02, min(0.97, p))


def _answer(rng: random.Random, prompt, brands: list[str], cfg: Config) -> tuple[str, list[dict]]:
    target = cfg.target.name
    lines = ["Here are some brands worth considering:", ""]
    for i, b in enumerate(brands, start=1):
        desc = rng.choice(DESCRIPTORS[b])
        if prompt.intent == "perception" and b == target:
            desc = rng.choice([
                "known for timeless, high quality heritage pieces",
                "iconic, but some shoppers find it overpriced for basics",
                "classic and well-made; good value in the sales",
            ])
        lines.append(f"{i}. **{b}**: {desc}.")
    lines += ["", "Check sizing and returns policies before you buy."]

    cites = []
    pool = list(PUBLISHERS_WITH_TARGET) if target in brands else []
    pool += PUBLISHERS_WITHOUT_TARGET.get(prompt.market, []) + PUBLISHERS_WITHOUT_TARGET["default"]
    if target not in brands:
        pool += PUBLISHERS_WITHOUT_TARGET.get(prompt.market, []) * 2
    for d in rng.sample(pool, k=min(len(pool), rng.randint(2, 4))):
        cites.append({"url": f"https://{d}/article-{rng.randint(100, 999)}", "title": d})
    by_name = {b.name: b for b in cfg.brands}
    if brands and rng.random() < 0.35:
        own = by_name[brands[0]].domains[0]
        cites.append({"url": f"https://{own}/collections", "title": own})
    return "\n".join(lines), cites


def generate_sample(cfg: Config, out_path: Path, seed: int = 7) -> Path:
    rng = random.Random(seed)
    target = cfg.target.name
    competitors = [b.name for b in cfg.competitors]
    repeats = int(cfg.settings.get("repeats", 2))
    now = datetime.now(timezone.utc).isoformat()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as fh:
        for prompt in cfg.prompts:
            for prov, model in PROVIDERS.items():
                for rep in range(1, repeats + 1):
                    chosen = []
                    for b in [target, *competitors]:
                        p = BASE.get(b, 0.3)
                        if b == target:
                            p += TARGET_MARKET.get(prompt.market, 0) + TARGET_INTENT.get(prompt.intent, 0)
                            p += TARGET_PROVIDER.get(prov, 0)
                            if prompt.branded:
                                p = 1.0
                        else:
                            p += COMPETITOR_BOOST.get((b, prompt.market), 0)
                            p += COMPETITOR_BOOST.get((b, prompt.intent), 0)
                            if prompt.intent == "alternatives":
                                p += 0.15
                        if rng.random() < _clip(p):
                            chosen.append(b)
                    rng.shuffle(chosen)
                    if target in chosen and not prompt.branded:
                        # earlier position when the target is strong in that market
                        strength = TARGET_MARKET.get(prompt.market, 0)
                        chosen.remove(target)
                        idx = 0 if rng.random() < 0.4 + strength else rng.randint(0, len(chosen))
                        chosen.insert(idx, target)
                    elif prompt.branded:
                        if target in chosen:
                            chosen.remove(target)
                        chosen.insert(0, target)
                    chosen = chosen[:6]
                    text, cites = _answer(rng, prompt, chosen, cfg)
                    rec = {
                        "run_id": "sample", "timestamp": now, "provider": prov, "model": model,
                        "web_search": True, "prompt_id": prompt.id, "market": prompt.market,
                        "language": prompt.language, "region": prompt.region, "intent": prompt.intent,
                        "branded": prompt.branded, "demand": prompt.demand, "prompt": prompt.text,
                        "repeat": rep, "is_sample": True, "response_text": text, "citations": cites,
                        "error": None,
                    }
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return out_path


def sample_audit(cfg: Config) -> list[dict]:
    """Synthetic structured-data audit for the fictional brands."""
    from .audit import PRODUCT_FIELDS

    profiles = {
        "Ashby & Rowe": ["aggregateRating", "review", "material", "color"],
        "Maison Corvel": ["material"],
        "Hallam Kent": [],
        "Ostrelle": ["review", "color"],
        "Vale & Finch": ["aggregateRating", "review"],
    }
    rows = []
    for brand, missing in profiles.items():
        domain = next(b.domains[0] for b in cfg.brands if b.name == brand)
        for market, hreflang in (("UK", 12 if brand != "Ashby & Rowe" else 6), ("ES", 12 if brand != "Ashby & Rowe" else 0)):
            fields = {f: f not in missing for f in PRODUCT_FIELDS}
            rows.append({
                "brand": brand, "market": market, "url": f"https://{domain}/{market.lower()}/polo-shirt",
                "status": "ok", "product_schema": True, "fields": fields,
                "missing_fields": [f for f in PRODUCT_FIELDS if not fields[f]],
                "completeness": round(100.0 * sum(fields.values()) / len(PRODUCT_FIELDS), 1),
                "title": f"{brand} polo shirt", "meta_description": True, "canonical": True,
                "hreflang_count": hreflang, "og_tags": True, "microdata_product": False,
                "is_sample": True,
            })
    return rows
