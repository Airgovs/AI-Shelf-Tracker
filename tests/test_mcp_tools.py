"""The MCP tools, run against a throwaway copy of the project."""

import shutil

import pytest

from ai_shelf import mcp_tools as t
from ai_shelf.config import ROOT


@pytest.fixture()
def home(tmp_path, monkeypatch):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    monkeypatch.setenv("AI_SHELF_HOME", str(tmp_path))
    return tmp_path


def test_list_questions(home):
    qs = t.list_questions("UK")
    assert len(qs) == 7 and qs[0]["number"] == 1
    assert [q["type"] for q in qs].count("branded") == 2


def test_record_answer_creates_sheet_and_guards_duplicates(home):
    msg = t.record_answer("ChatGPT", "1", "Try Lacoste, Sunspel and Ralph Lauren. https://www.gq-magazine.co.uk/x")
    assert "run 1" in msg and (home / "paste" / "chatgpt_run1.txt").exists()
    with pytest.raises(ValueError, match="already has an answer"):
        t.record_answer("openai", "1", "Another answer")
    assert "run 2" in t.record_answer("chatgpt", "1", "Sunspel first.", run=2)
    assert "Replaced" in t.record_answer("chatgpt", "1", "Sunspel and Asket.", run=2, overwrite=True)
    with pytest.raises(ValueError, match="Unknown app"):
        t.record_answer("bing", "1", "x")
    with pytest.raises(ValueError, match="1-7"):
        t.record_answer("claude", "9", "x")


def test_other_market_question_is_added_to_existing_sheet(home):
    t.record_answer("claude", "1", "Lacoste.")
    t.record_answer("claude", "1", "Lacoste y Ralph Lauren.", market="ES")
    names = {row["sheet"]: row for row in t.progress()}
    assert names["claude_run1.txt"]["answered"] == 2


def test_results_and_dashboard(home):
    t.record_answer("google", "1", "Sunspel, Lacoste and Ralph Lauren. https://www.gq-magazine.co.uk/a")
    t.record_answer("google", "2", "Sunspel and Asket.")
    t.record_answer("google", "7", "Worth it on sale, but you're paying for the name.")
    s = t.visibility_summary()
    assert s["target"] == "Ralph Lauren" and s["answers"]["headline_responses"] == 2
    assert s["target_stats"]["mention_rate"] == 50.0
    assert t.ai_sources("google")["Google AI Mode"]["top_websites"][0]["website"] == "gq-magazine.co.uk"
    assert t.brand_tone()["by_ai"][0]["tone"] in {"negative", "mixed"}
    assert isinstance(t.gaps(), list)
    msg = t.build_dashboard(publish=True)
    assert (home / "output" / "dashboard.html").exists() and (home / "docs" / "index.html").exists()
    assert "3 answers" in msg


def test_no_answers_yet(home):
    with pytest.raises(ValueError, match="No answers yet"):
        t.visibility_summary()
