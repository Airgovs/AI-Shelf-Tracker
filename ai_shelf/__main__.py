"""Command-line interface.

    python -m ai_shelf demo                 # run everything on synthetic demo data (no keys needed)
    python -m ai_shelf collect --dry-run    # show how many API calls a real run will make
    python -m ai_shelf run                  # collect + analyse + dashboard (real data)
    python -m ai_shelf audit                # structured-data audit of URLs in config/audit_urls.yaml
    python -m ai_shelf analyse              # rebuild the report from saved answers
    python -m ai_shelf dashboard --publish  # render the dashboard and copy it to docs/ for GitHub Pages

Free mode (no API keys): copy and paste answers from the AI apps
    python -m ai_shelf paste-sheet          # create paste/claude.txt, chatgpt.txt, gemini.txt, perplexity.txt
    python -m ai_shelf import-paste         # read the filled-in sheets and build the dashboard
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from .analyse import build_history, build_report, load_jsonl, save_report
from .audit import audit_pages
from .collect import collect
from .config import CONFIG_DIR, ROOT, _load_yaml, load_config
from .dashboard import render_dashboard
from .manual import import_sheets, make_sheets, save_records
from .sample import generate_sample, sample_audit

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
SAMPLE = ROOT / "data" / "sample"
OUTPUT = ROOT / "output"
DOCS = ROOT / "docs"
PASTE = ROOT / "paste"


def _split(v: str | None) -> list[str] | None:
    return [x.strip() for x in v.split(",") if x.strip()] if v else None


def _latest_raw() -> list[Path]:
    files = sorted(RAW.glob("responses_*.jsonl"))
    return files[-1:] if files else []


def _load_audit() -> list[dict] | None:
    p = PROCESSED / "schema_audit.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def cmd_demo(args) -> None:
    cfg = load_config(CONFIG_DIR, brands_file="brands.sample.yaml")
    raw_path = generate_sample(cfg, SAMPLE / "responses_sample.jsonl")
    audit = sample_audit(cfg)
    (SAMPLE / "schema_audit_sample.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    report = build_report(load_jsonl([raw_path]), cfg, audit)
    save_report(report, SAMPLE / "report_sample.json")
    out = render_dashboard(report, OUTPUT / "dashboard_demo.html")
    print(f"Demo data:  {raw_path}")
    print(f"Report:     {SAMPLE / 'report_sample.json'}")
    print(f"Dashboard:  {out}")
    if args.publish:
        DOCS.mkdir(exist_ok=True)
        shutil.copy(out, DOCS / "index.html")
        print(f"Published:  {DOCS / 'index.html'} (serve with GitHub Pages from /docs)")


def cmd_collect(args) -> Path | None:
    cfg = load_config()
    return collect(cfg, RAW, markets=_split(args.markets), providers=_split(args.providers),
                   limit=args.limit, dry_run=args.dry_run)


def cmd_audit(args) -> None:
    cfg = load_config()
    pages = (_load_yaml(CONFIG_DIR / "audit_urls.yaml").get("pages")) or []
    if not pages:
        print("No pages listed. Add product URLs to config/audit_urls.yaml first.")
        return
    results = audit_pages(pages, cfg.settings.get("audit", {}))
    PROCESSED.mkdir(parents=True, exist_ok=True)
    out = PROCESSED / "schema_audit.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved audit to {out}. Run `python -m ai_shelf analyse` to include it in the report.")


def cmd_analyse(args) -> Path:
    cfg = load_config()
    inputs = [Path(p) for p in args.input] if args.input else (
        sorted(RAW.glob("responses_*.jsonl")) if args.all else _latest_raw())
    if not inputs:
        sys.exit("No saved answers found in data/raw. Run `python -m ai_shelf collect` first.")
    print("Analysing: " + ", ".join(p.name for p in inputs))
    raw = load_jsonl(inputs)
    ok = [r for r in raw if not r.get("error")]
    if not ok:
        first = next((r["error"] for r in raw if r.get("error")), "no answers")
        sys.exit("Every API call in this run failed, so there is nothing to analyse.\n"
                 f"First error: {first[:300]}")
    all_files = sorted(RAW.glob("responses_*.jsonl"))
    history = build_history(load_jsonl(all_files), cfg) if all_files else None
    report = build_report(raw, cfg, _load_audit(), history)
    out = save_report(report, PROCESSED / "report.json")
    print(f"Report saved to {out}")
    return out


def cmd_dashboard(args) -> None:
    report_path = Path(args.report) if args.report else PROCESSED / "report.json"
    if not report_path.exists():
        sys.exit(f"{report_path} not found. Run `python -m ai_shelf analyse` first.")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    out = render_dashboard(report, OUTPUT / "dashboard.html")
    print(f"Dashboard: {out}")
    if args.publish:
        DOCS.mkdir(exist_ok=True)
        shutil.copy(out, DOCS / "index.html")
        print(f"Published: {DOCS / 'index.html'} (serve with GitHub Pages from /docs)")


def cmd_paste_sheet(args) -> None:
    cfg = load_config()
    markets = None if (args.markets or "").lower() == "all" else (_split(args.markets) or ["UK"])
    written = make_sheets(cfg, PASTE, markets=markets, assistants=_split(args.apps), force=args.force)
    n = len([p for p in cfg.prompts if not markets or p.market in markets])
    for path in written:
        print(f"Created {path.relative_to(ROOT)}  ({n} questions)")
    if written:
        print("\nOpen each file, ask each question in that app (new chat each time), paste the answer"
              " under it and save.\nThen run: python -m ai_shelf import-paste")


def cmd_import_paste(args) -> None:
    cfg = load_config()
    if not PASTE.exists():
        sys.exit("No paste/ folder yet. Run `python -m ai_shelf paste-sheet` first.")
    records, stats = import_sheets(cfg, PASTE)
    for name, st in stats.items():
        line = f"  {name:<16} {st['answered']} answered, {st['empty']} still empty"
        if st["unrecognised"]:
            line += f", {st['unrecognised']} unrecognised blocks (check the ##### lines weren't edited)"
        print(line)
    if not records:
        sys.exit("No answers found yet. Paste at least one answer into a file in paste/ and save it.")
    path = save_records(records, RAW)
    print(f"Saved {len(records)} answers to {path.relative_to(ROOT)}")
    args.input, args.all = [str(path)], False
    cmd_analyse(args)
    args.report = None
    cmd_dashboard(args)


def cmd_run(args) -> None:
    path = cmd_collect(args)
    if not path:
        return
    args.input, args.all = [str(path)], False
    cmd_analyse(args)
    args.report = None
    cmd_dashboard(args)


def main(argv: list[str] | None = None) -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass

    ap = argparse.ArgumentParser(prog="ai_shelf", description="Measure brand visibility in AI shopping answers.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("demo", help="Run the full pipeline on synthetic demo data (fictional brands)")
    p.add_argument("--publish", action="store_true", help="Copy the dashboard to docs/index.html")
    p.set_defaults(func=cmd_demo)

    for name, func, help_ in (("collect", cmd_collect, "Ask the AI assistants every prompt"),
                              ("run", cmd_run, "collect + analyse + dashboard")):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--markets", help="Comma-separated market codes, e.g. UK,ES,MX")
        p.add_argument("--providers", help="Comma-separated: openai,anthropic,gemini,perplexity")
        p.add_argument("--limit", type=int, help="Only send the first N prompts (for testing)")
        p.add_argument("--dry-run", action="store_true", help="Count the API calls without sending anything")
        if name == "run":
            p.add_argument("--publish", action="store_true", help="Copy the dashboard to docs/index.html")
        p.set_defaults(func=func)

    p = sub.add_parser("paste-sheet", help="Free mode: create fill-in sheets to paste answers from the AI apps")
    p.add_argument("--markets", help="Comma-separated market codes, or 'all' (default: UK)")
    p.add_argument("--apps", help="Comma-separated: claude,chatgpt,gemini,perplexity,google (default: all)")
    p.add_argument("--force", action="store_true", help="Replace sheets that already contain answers")
    p.set_defaults(func=cmd_paste_sheet)

    p = sub.add_parser("import-paste", help="Free mode: read the filled-in sheets and build the dashboard")
    p.add_argument("--publish", action="store_true", help="Copy the dashboard to docs/index.html")
    p.set_defaults(func=cmd_import_paste)

    p = sub.add_parser("audit", help="Structured-data audit of pages in config/audit_urls.yaml")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("analyse", help="Build report.json from saved answers")
    p.add_argument("--input", nargs="*", help="Specific responses_*.jsonl files")
    p.add_argument("--all", action="store_true", help="Combine every saved run")
    p.set_defaults(func=cmd_analyse)

    p = sub.add_parser("dashboard", help="Render the dashboard from report.json")
    p.add_argument("--report", help="Path to a report.json (default: data/processed/report.json)")
    p.add_argument("--publish", action="store_true", help="Copy the dashboard to docs/index.html")
    p.set_defaults(func=cmd_dashboard)

    args = ap.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
