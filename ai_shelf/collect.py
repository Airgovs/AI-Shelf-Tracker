"""Send every prompt to every enabled AI assistant and save the raw answers."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .providers import CLIENTS, DISPLAY_NAMES, ProviderError, enabled_providers


def collect(cfg: Config, out_dir: Path, markets: list[str] | None = None,
            providers: list[str] | None = None, limit: int | None = None,
            dry_run: bool = False) -> Path | None:
    prompts = [p for p in cfg.prompts if not markets or p.market in markets]
    if limit:
        prompts = prompts[:limit]

    active = enabled_providers(cfg.providers, require_keys=not dry_run)
    if providers:
        active = {k: v for k, v in active.items() if k in providers}
    repeats = int(cfg.settings.get("repeats", 1))
    delay = float(cfg.settings.get("delay_seconds", 1.0))

    total = len(prompts) * len(active) * repeats
    print(f"Prompts: {len(prompts)}  |  AI assistants: {len(active)}  |  repeats: {repeats}")
    print(f"Total API calls: {total}")
    if dry_run:
        for name in active:
            print(f"  - {DISPLAY_NAMES[name]} ({active[name]['model']})")
        print("\nDry run only: nothing was sent.")
        return None
    if not active:
        print("No AI assistants have API keys set. See .env.example.")
        return None

    out_dir.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    out_path = out_dir / f"responses_{run_id}.jsonl"

    done, failed = 0, 0
    with open(out_path, "w", encoding="utf-8") as fh:
        for prompt in prompts:
            for name, pcfg in active.items():
                for rep in range(1, repeats + 1):
                    record = {
                        "run_id": run_id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "provider": name,
                        "model": pcfg["model"],
                        "web_search": bool(pcfg.get("web_search")),
                        "prompt_id": prompt.id,
                        "market": prompt.market,
                        "language": prompt.language,
                        "region": prompt.region,
                        "intent": prompt.intent,
                        "branded": prompt.branded,
                        "demand": prompt.demand,
                        "prompt": prompt.text,
                        "repeat": rep,
                        "is_sample": False,
                        "response_text": "",
                        "citations": [],
                        "error": None,
                    }
                    try:
                        ans = CLIENTS[name](prompt.text, pcfg, pcfg["_key"])
                        record["response_text"] = ans.text
                        record["citations"] = ans.citations
                        if ans.raw_model:
                            record["model"] = ans.raw_model
                    except ProviderError as exc:
                        record["error"] = str(exc)
                        failed += 1
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                    fh.flush()
                    done += 1
                    status = ("error: " + record["error"][:120]) if record["error"] else "ok"
                    print(f"[{done}/{total}] {prompt.id:<28} {DISPLAY_NAMES[name]:<20} {status}")
                    time.sleep(delay)

    print(f"\nSaved {done} answers ({failed} errors) to {out_path}")
    if failed:
        print("Check the 'error' field in the file. Common causes: wrong model name, "
              "missing billing on the API account, or rate limits.")
    return out_path
