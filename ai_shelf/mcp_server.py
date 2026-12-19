"""AI Shelf as an MCP server: record AI answers and ask about the results from Claude.

Run:  python -m ai_shelf.mcp_server      (stdio; see docs/mcp.md for setup)
"""

from __future__ import annotations

import functools

try:  # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as _Server
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # 1.x
    from mcp.server.fastmcp import FastMCP as _Server
    from mcp.server.fastmcp.exceptions import ToolError

from . import mcp_tools as t

INSTRUCTIONS = """AI Shelf measures how a brand shows up when shoppers ask AI assistants for advice.
Workflow: list_questions shows the numbered questions. When the user pastes an answer from an AI app,
call record_answer with the app (claude, chatgpt, gemini, perplexity or google for Google AI Mode),
the question number and the full answer text, including any source links, exactly as pasted.
Then use visibility_summary, gaps, ai_sources and brand_tone to answer questions about the results,
and build_dashboard to rebuild the HTML dashboard. Figures are % of unbranded answers (questions that
don't name the brand); say so when you quote them, and note the sample size."""

server = _Server("ai-shelf", instructions=INSTRUCTIONS)


def friendly(fn):
    """Send the tool's own explanation back to Claude instead of a generic error."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (ValueError, FileNotFoundError) as exc:
            raise ToolError(str(exc)) from exc
    return wrapper


@server.tool()
@friendly
def list_questions(market: str = "UK") -> list[dict]:
    """List the shopper questions for a market (UK, FR, DE, ES, IT, AE, MX, BR), numbered,
    each marked branded (names the brand) or unbranded."""
    return t.list_questions(market)


@server.tool()
@friendly
def record_answer(app: str, question: str, answer: str, run: int | None = None,
                  market: str = "UK", overwrite: bool = False) -> str:
    """Save one AI app's answer to one question.

    app: claude, chatgpt, gemini, perplexity or google (Google AI Mode).
    question: the question number from list_questions (e.g. "3"), its id, or its exact text.
    answer: the full answer exactly as the user pasted it, including source links.
    run: which collection run (1, 2, ...). Leave empty to use the latest run; you'll be told
         if that run already has this answer, so you can start a new run or overwrite.
    """
    return t.record_answer(app, question, answer, run=run, market=market, overwrite=overwrite)


@server.tool()
@friendly
def progress() -> list[dict]:
    """How many questions each sheet (app and run) has answered and still empty."""
    return t.progress()


@server.tool()
@friendly
def visibility_summary(top: int = 10) -> dict:
    """Headline results: the target brand's mention rate, share of voice, named-first and
    top-3 rates, rank, a brand leaderboard, and target vs top competitor by AI and by question type."""
    return t.visibility_summary(top)


@server.tool()
@friendly
def gaps(limit: int = 5) -> list[dict]:
    """The biggest gaps vs competitors (market x question type), ranked by gap x demand x value,
    with suggested actions and the websites AI cites when competitors win."""
    return t.gaps(limit)


@server.tool()
@friendly
def ai_sources(app: str | None = None, top: int = 10) -> dict:
    """Which websites each AI links to in its answers. Optionally just one app."""
    return t.ai_sources(app, top)


@server.tool()
@friendly
def brand_tone() -> dict:
    """How each AI describes the brand when asked if it's worth the money, with the positive and
    negative words found, plus which competitors are offered as alternatives."""
    return t.brand_tone()


@server.tool()
@friendly
def build_dashboard(publish: bool = False) -> str:
    """Rebuild the HTML dashboard from all recorded answers. publish=true also copies it to
    docs/index.html for GitHub Pages (then commit and push)."""
    return t.build_dashboard(publish)


def main() -> None:
    server.run()


if __name__ == "__main__":
    main()
