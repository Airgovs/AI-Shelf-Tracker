"""Paste-in mode: sheets are created, filled in, and read back correctly."""

from ai_shelf.config import load_config
from ai_shelf.manual import import_sheets, make_sheets, parse_sheet


def _fill(path, answers: dict[str, str]):
    """Paste an answer under the block for each prompt id."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        out.append(line)
        if line.startswith(">> Paste the answer below"):
            pid = current
            if pid in answers:
                out.append(answers[pid])
        if line.startswith("##### ai-shelf |"):
            current = line.split("|")[1].strip()
    path.write_text("\n".join(out), encoding="utf-8")


def test_sheets_round_trip(tmp_path):
    cfg = load_config()
    paths = make_sheets(cfg, tmp_path, markets=["UK"], assistants=["chatgpt", "claude"])
    assert [p.name for p in paths] == ["chatgpt.txt", "claude.txt"]
    blocks = parse_sheet(paths[0].read_text(encoding="utf-8"))
    assert len(blocks) == 7 and all(b["answer"] == "" for b in blocks)

    _fill(paths[0], {
        "UK-category_discovery": "Top picks:\n\n1. **Lacoste**: classic.\n2. **Ralph Lauren**: timeless.\n"
                                 "Sources: [GQ](https://www.gq-magazine.co.uk/article/best-polo-shirts)",
        "UK-perception": "Ralph Lauren is iconic, though some find it overpriced.",
    })
    records, stats = import_sheets(cfg, tmp_path)
    assert stats["chatgpt.txt"] == {"answered": 2, "empty": 5, "unrecognised": 0}
    assert stats["claude.txt"]["answered"] == 0
    rec = next(r for r in records if r["prompt_id"] == "UK-category_discovery")
    assert rec["provider"] == "openai" and rec["capture"] == "manual" and not rec["branded"]
    assert "Lacoste" in rec["response_text"] and ">>" not in rec["response_text"]


def test_existing_answers_are_not_overwritten(tmp_path):
    cfg = load_config()
    (path,) = make_sheets(cfg, tmp_path, markets=["UK"], assistants=["gemini"])
    _fill(path, {"UK-gifting": "A Barbour jacket."})
    assert make_sheets(cfg, tmp_path, markets=["UK"], assistants=["gemini"]) == []
    assert "Barbour" in path.read_text(encoding="utf-8")
