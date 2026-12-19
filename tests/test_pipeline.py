"""End-to-end run on the synthetic demo data."""

from ai_shelf.analyse import build_report, load_jsonl
from ai_shelf.config import CONFIG_DIR, load_config
from ai_shelf.dashboard import render_dashboard
from ai_shelf.sample import generate_sample, sample_audit


def test_demo_pipeline(tmp_path):
    cfg = load_config(CONFIG_DIR, brands_file="brands.sample.yaml")
    raw = generate_sample(cfg, tmp_path / "r.jsonl")
    report = build_report(load_jsonl([raw]), cfg, sample_audit(cfg))

    assert report["meta"]["is_sample"] is True
    assert report["counts"]["errors"] == 0
    assert report["counts"]["headline_responses"] > 0
    names = {r["brand"] for r in report["summary"]}
    assert cfg.target.name in names
    for row in report["summary"]:
        assert 0 <= row["mention_rate"] <= 100
    scores = [o["score"] for o in report["opportunities"]]
    assert scores == sorted(scores, reverse=True)

    out = render_dashboard(report, tmp_path / "d.html")
    html = out.read_text(encoding="utf-8")
    assert "Demo data" in html or "demo data" in html
    assert "</script>" in html


def test_real_config_loads():
    cfg = load_config()
    assert cfg.target.name
    branded = [p for p in cfg.prompts if p.branded]
    assert branded and all(cfg.target.name in p.text for p in branded)
    assert all("{target}" not in p.text for p in cfg.prompts)
