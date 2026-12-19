"""The work behind each AI Shelf MCP tool, as plain functions (easy to test).

The folder they work in is the AI Shelf project folder, or AI_SHELF_HOME if set.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from .analyse import build_history, build_report, load_jsonl
from .config import ROOT, load_config
from .dashboard import render_dashboard
from .manual import ASSISTANTS, HEADER_RE, import_sheets, make_sheets, parse_sheet, save_records, write_answer

APP_ALIASES = {
    "claude": "claude", "anthropic": "claude",
    "chatgpt": "chatgpt", "openai": "chatgpt", "gpt": "chatgpt",
    "gemini": "gemini",
    "perplexity": "perplexity",
    "google": "google", "google ai mode": "google", "ai mode": "google", "google ai": "google",
}


def home() -> Path:
    return Path(os.environ.get("AI_SHELF_HOME") or ROOT)


def _cfg():
    return load_config(home() / "config")


def _app(name: str) -> str:
    key = APP_ALIASES.get(name.strip().lower())
    if not key:
        raise ValueError(f"Unknown app '{name}'. Use one of: claude, chatgpt, gemini, perplexity, google.")
    return key


def _prompts_for(cfg, market: str):
    market = market.upper()
    ps = [p for p in cfg.prompts if p.market == market]
    if not ps:
        raise ValueError(f"No questions for market '{market}'. Markets: {', '.join(cfg.markets)}")
    return ps


def _question(cfg, question: str | int, market: str):
    """A question by number (1 = first for the market), by id, or by its exact text."""
    ps = _prompts_for(cfg, market)
    q = str(question).strip()
    if q.isdigit():
        n = int(q)
        if not 1 <= n <= len(ps):
            raise ValueError(f"Question number must be 1-{len(ps)} for {market.upper()}.")
        return ps[n - 1]
    for p in cfg.prompts:
        if p.id.lower() == q.lower() or p.text.strip().lower() == q.lower():
            return p
    raise ValueError(f"Couldn't find question '{question}'. Use list_questions to see the numbers.")


# --------------------------------------------------------------------------- #
# Tools
# --------------------------------------------------------------------------- #

def list_questions(market: str = "UK") -> list[dict]:
    cfg = _cfg()
    return [
        {"number": i, "id": p.id, "question": p.text,
         "type": "branded" if p.branded else "unbranded"}
        for i, p in enumerate(_prompts_for(cfg, market), start=1)
    ]


def _runs(app: str) -> dict[int, Path]:
    out = {}
    for f in (home() / "paste").glob(f"{app}*.txt"):
        m = re.fullmatch(rf"{app}(?:_run(\d+))?", f.stem)
        if m:
            out[int(m.group(1) or 1)] = f
    return out


def _has_answer(path: Path, prompt_id: str) -> bool:
    return any(b["prompt_id"] == prompt_id and b["answer"] for b in parse_sheet(path.read_text(encoding="utf-8")))


def _ensure_sheet(path: Path, app: str, prompt, cfg) -> None:
    """Create the sheet if needed, and add the question's block if it isn't there."""
    if not path.exists():
        with tempfile.TemporaryDirectory() as tmp:
            make_sheets(cfg, Path(tmp), markets=[prompt.market], assistants=[app], force=True)
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(Path(tmp) / f"{app}.txt"), path)
    text = path.read_text(encoding="utf-8")
    if not any(HEADER_RE.match(l.strip()) and l.split("|")[1].strip() == prompt.id for l in text.splitlines()):
        app_name = ASSISTANTS[app][1].split(" (")[0]
        text = text.rstrip("\n") + "\n\n" + "\n".join([
            f"##### ai-shelf | {prompt.id} | {app} #####",
            f">> Ask {app_name}:   {prompt.text}",
            ">> Paste the answer below:", "", "",
        ]) + "\n"
        path.write_text(text, encoding="utf-8")


def record_answer(app: str, question: str | int, answer: str, run: int | None = None,
                  market: str = "UK", overwrite: bool = False) -> str:
    if not answer or not answer.strip():
        raise ValueError("The answer is empty.")
    cfg = _cfg()
    a = _app(app)
    prompt = _question(cfg, question, market)
    runs = _runs(a)
    if run is None:
        run = max(runs) if runs else 1
        if run in runs and _has_answer(runs[run], prompt.id) and not overwrite:
            raise ValueError(
                f"{ASSISTANTS[a][1].split(' (')[0]} run {run} already has an answer to “{prompt.text}”. "
                f"Use run={run + 1} to start a new run, or overwrite=true to replace it.")
    path = runs.get(run) or home() / "paste" / f"{a}_run{run}.txt"
    _ensure_sheet(path, a, prompt, cfg)
    status = write_answer(path, prompt.id, answer, overwrite=overwrite)
    return (f"{status.capitalize()}: {ASSISTANTS[a][1].split(' (')[0]}, run {run}, "
            f"“{prompt.text}” ({'branded' if prompt.branded else 'unbranded'}) in paste/{path.name}.")


def progress() -> list[dict]:
    paste = home() / "paste"
    if not paste.exists():
        return []
    _, stats = import_sheets(_cfg(), paste)
    return [{"sheet": k, **v} for k, v in stats.items()]


def _report():
    cfg = _cfg()
    records, _ = import_sheets(cfg, home() / "paste")
    if not records:
        raise ValueError("No answers yet. Record some with record_answer first.")
    return cfg, records, build_report(records, cfg)


def visibility_summary(top: int = 10) -> dict:
    cfg, _, r = _report()
    T = r["target"]
    rows = sorted(r["summary"], key=lambda x: -x["mention_rate"])
    t = next(x for x in rows if x["brand"] == T)

    def vs_leader(group, labels):
        out = []
        for k, v in group.items():
            comp = max((b for b in v["rates"] if b != T), key=lambda b: v["rates"][b])
            out.append({"group": labels.get(k, k), "answers": v["n"], T: v["rates"][T],
                        "top_competitor": comp, "competitor_rate": v["rates"][comp]})
        return out

    return {
        "target": T,
        "answers": r["counts"],
        "note": "Rates are % of unbranded answers (questions that don't name the target brand).",
        "target_stats": {
            "mention_rate": t["mention_rate"], "share_of_voice": t["share_of_voice"],
            "named_first": t["first_mention_rate"], "named_in_top3": t["top3_rate"],
            "rank": [x["brand"] for x in rows].index(T) + 1, "of_brands": len(rows),
        },
        "leaderboard": [{"brand": x["brand"], "mention_rate": x["mention_rate"],
                         "named_first": x["first_mention_rate"], "named_in_top3": x["top3_rate"]}
                        for x in rows[:top]],
        "by_ai": vs_leader(r["by_provider"], r["providers"]),
        "by_question_type": vs_leader(r["by_intent"], r["intents"]),
    }


def gaps(limit: int = 5) -> list[dict]:
    _, _, r = _report()
    return [{k: o[k] for k in ("rank", "market_label", "intent_label", "target_rate", "leader",
                               "leader_rate", "gap_pp", "score", "publishers_when_lost", "actions")}
            for o in r["opportunities"][:limit]]


def ai_sources(app: str | None = None, top: int = 10) -> dict:
    _, _, r = _report()
    c = r["citations_by_provider"]["providers"]
    wanted = None
    if app:
        wanted = ASSISTANTS[_app(app)][0]
    out = {}
    for p, v in c.items():
        if wanted and p != wanted:
            continue
        doms = sorted(v["domains"].items(), key=lambda kv: -kv[1])[:top]
        out[v["name"]] = {"answers": v["answers"], "answers_with_links": v["answers_with_sources"],
                          "top_websites": [{"website": d, "answers": n} for d, n in doms]}
    return out


def brand_tone() -> dict:
    _, _, r = _report()
    p = r["perception"]
    return {
        "target": r["target"],
        "method": "Whole answer to 'Is <brand> worth the money?'; positive/negative = one word list "
                  "at least 2:1 over the other; mixed = both; neutral = neither.",
        "overall": p["tone"],
        "by_ai": p["by_ai"],
        "named_as_alternatives": p["named_as_alternatives"],
    }


def build_dashboard(publish: bool = False) -> str:
    cfg, records, _ = _report()
    raw_dir = home() / "data" / "raw"
    path = save_records(records, raw_dir)
    history = build_history(load_jsonl(sorted(raw_dir.glob("responses_*.jsonl"))), cfg)
    report = build_report(records, cfg, None, history)
    processed = home() / "data" / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    (processed / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    out = render_dashboard(report, home() / "output" / "dashboard.html")
    msg = f"Built the dashboard from {len(records)} answers: {out}"
    if publish:
        (home() / "docs").mkdir(exist_ok=True)
        shutil.copy(out, home() / "docs" / "index.html")
        msg += f"\nCopied to {home() / 'docs' / 'index.html'}. Commit and push to update the live page."
    return msg
