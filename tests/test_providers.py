"""Response parsing for each provider, using trimmed example payloads."""

from ai_shelf.providers import parse_anthropic, parse_gemini, parse_openai, parse_perplexity


def test_openai():
    data = {"model": "m", "output": [
        {"type": "web_search_call"},
        {"type": "message", "content": [{"type": "output_text", "text": "Try Lacoste.",
            "annotations": [{"type": "url_citation", "url": "https://gq.com/a", "title": "GQ"}]}]},
    ]}
    a = parse_openai(data)
    assert a.text == "Try Lacoste." and a.citations[0]["url"] == "https://gq.com/a"


def test_anthropic():
    data = {"model": "m", "content": [
        {"type": "server_tool_use"},
        {"type": "web_search_tool_result", "content": []},
        {"type": "text", "text": "Lacoste ", "citations": [{"url": "https://esquire.com/b", "title": "E"}]},
        {"type": "text", "text": "and GANT."},
    ]}
    a = parse_anthropic(data)
    assert a.text == "Lacoste and GANT." and len(a.citations) == 1


def test_gemini():
    data = {"modelVersion": "m", "candidates": [{
        "content": {"parts": [{"text": "Lacoste is great."}]},
        "groundingMetadata": {"groundingChunks": [{"web": {"uri": "https://vertexaisearch.cloud.google.com/r/1", "title": "vogue.com"}}]},
    }]}
    a = parse_gemini(data)
    assert a.text == "Lacoste is great." and a.citations[0]["title"] == "vogue.com"


def test_perplexity_both_citation_formats():
    a = parse_perplexity({"choices": [{"message": {"content": "x"}}], "citations": ["https://a.com", "https://a.com"]})
    assert [c["url"] for c in a.citations] == ["https://a.com"]
    b = parse_perplexity({"choices": [{"message": {"content": "x"}}], "search_results": [{"url": "https://b.com", "title": "B"}]})
    assert b.citations[0]["title"] == "B"
