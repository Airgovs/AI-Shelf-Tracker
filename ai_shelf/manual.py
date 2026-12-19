"""Free paste-in mode: ask the questions in the normal AI apps, paste the answers in.

    python -m ai_shelf paste-sheet          # creates paste/claude.txt, chatgpt.txt, gemini.txt, perplexity.txt, google.txt
    (open each file, ask each question in that app, paste the answer under it, save)
    python -m ai_shelf import-paste         # reads the files and builds the dashboard

No API keys or credit needed, and the answers are exactly what shoppers see in the apps.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .config import Config

# file name -> (provider id used in reports, app name shown in the sheet)
ASSISTANTS = {
    "claude": ("anthropic", "Claude (claude.ai)"),
    "chatgpt": ("openai", "ChatGPT (chatgpt.com)"),
    "gemini": ("gemini", "Gemini (gemini.google.com)"),
    "perplexity": ("perplexity", "Perplexity (perplexity.ai)"),
    "google": ("google_ai", "Google AI Mode (google.com)"),
}

HEADER_RE = re.compile(r"^#####\s*ai-shelf\s*\|\s*(?P<pid>[^|]+?)\s*\|\s*(?P<app>[^|#]+?)\s*#####\s*$")

SHEET_INTRO = """\
>> AI SHELF PASTE SHEET: {app}
>> How to fill this in:
>>   1. Open {app} in your browser. Use a NEW chat for every question
>>      (a temporary or incognito chat is best, so earlier chats don't affect the answer).
>>   2. Copy the question exactly, ask it, and wait for the full answer.
>>   3. Copy the WHOLE answer and paste it under the question, replacing nothing else.
>>      If the app lists sources or links, paste those too.
>>   4. Save the file (Ctrl+S, or Cmd+S on a Mac). You can stop and come back any time;
>>      empty answers are simply skipped.
>> Lines starting with >> are instructions and are ignored. Don't edit the ##### lines.
"""


def make_sheets(cfg: Config, out_dir: Path, markets: list[str] | None = None,
                assistants: list[str] | None = None, force: bool = False) -> list[Path]:
    prompts = [p for p in cfg.prompts if not markets or p.market in markets]
    names = assistants or list(ASSISTANTS)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name in names:
        if name not in ASSISTANTS:
            raise SystemExit(f"Unknown app '{name}'. Choose from: {', '.join(ASSISTANTS)}")
        path = out_dir / f"{name}.txt"
        if path.exists() and not force and _has_answers(path):
            print(f"  ! {path} already has answers in it, leaving it alone (use --force to replace)")
            continue
        app = ASSISTANTS[name][1]
        lines = [SHEET_INTRO.format(app=app), ""]
        for p in prompts:
            lines += [
                f"##### ai-shelf | {p.id} | {name} #####",
                f">> Ask {app.split(' (')[0]}:   {p.text}",
                ">> Paste the answer below:",
                "",
                "",
                "",
            ]
        path.write_text("\n".join(lines), encoding="utf-8")
        written.append(path)
    return written


def parse_sheet(text: str) -> list[dict]:
    """Return [{"prompt_id", "app", "answer"}] for every block, including empty ones."""
    blocks, current = [], None
    for line in text.splitlines():
        m = HEADER_RE.match(line.strip())
        if m:
            current = {"prompt_id": m["pid"].strip(), "app": m["app"].strip().lower(), "lines": []}
            blocks.append(current)
            continue
        if current is None or line.lstrip().startswith(">>"):
            continue
        current["lines"].append(line)
    out = []
    for b in blocks:
        out.append({"prompt_id": b["prompt_id"], "app": b["app"], "answer": "\n".join(b["lines"]).strip()})
    return out


def _has_answers(path: Path) -> bool:
    return any(b["answer"] for b in parse_sheet(path.read_text(encoding="utf-8")))


def import_sheets(cfg: Config, sheet_dir: Path) -> tuple[list[dict], dict]:
    """Turn filled-in sheets into the same records the API collector produces."""
    by_id = {p.id: p for p in cfg.prompts}
    now = datetime.now(timezone.utc)
    run_id = "manual-" + now.strftime("%Y%m%d-%H%M%S")
    records, stats = [], {}
    for path in sorted(sheet_dir.glob("*.txt")):
        filled = empty = unknown = 0
        for b in parse_sheet(path.read_text(encoding="utf-8")):
            prompt = by_id.get(b["prompt_id"])
            app = b["app"] if b["app"] in ASSISTANTS else path.stem
            if prompt is None or app not in ASSISTANTS:
                unknown += 1
                continue
            if not b["answer"]:
                empty += 1
                continue
            filled += 1
            records.append({
                "run_id": run_id,
                "timestamp": now.isoformat(),
                "provider": ASSISTANTS[app][0],
                "model": "consumer app (copy-paste)",
                "web_search": None,
                "capture": "manual",
                "prompt_id": prompt.id,
                "market": prompt.market,
                "language": prompt.language,
                "region": prompt.region,
                "intent": prompt.intent,
                "branded": prompt.branded,
                "demand": prompt.demand,
                "prompt": prompt.text,
                "repeat": 1,
                "is_sample": False,
                "response_text": b["answer"],
                "citations": [],
                "error": None,
            })
        stats[path.name] = {"answered": filled, "empty": empty, "unrecognised": unknown}
    return records, stats


def save_records(records: list[dict], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"responses_{records[0]['run_id']}.jsonl"
    with open(path, "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


def write_answer(path: Path, prompt_id: str, answer: str, overwrite: bool = False) -> str:
    """Put an answer under one question in a paste sheet.

    Returns "saved" or "replaced". Raises ValueError if the question isn't in the
    sheet, or if it already has an answer and overwrite is False.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    start = None
    for i, line in enumerate(lines):
        m = HEADER_RE.match(line.strip())
        if m and m["pid"].strip() == prompt_id:
            start = i
            break
    if start is None:
        raise ValueError(f"Question {prompt_id} is not in {path.name}")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if HEADER_RE.match(lines[j].strip()):
            end = j
            break
    instructions = [l for l in lines[start + 1:end] if l.lstrip().startswith(">>")]
    existing = "\n".join(l for l in lines[start + 1:end] if not l.lstrip().startswith(">>")).strip()
    if existing and not overwrite:
        raise ValueError(f"{prompt_id} already has an answer in {path.name}")
    block = [lines[start], *instructions, answer.strip(), "", ""]
    lines[start:end] = block
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "replaced" if existing else "saved"
