# AI Shelf MCP server

Use AI Shelf from inside Claude: paste an answer you got from ChatGPT, Gemini, Perplexity, Google AI Mode or Claude, and Claude files it under the right question. Then ask about the results in plain English.

> "Here's ChatGPT's answer to question 3: …" → saved to `paste/chatgpt_run3.txt`
> "How is Ralph Lauren doing on Google?" · "Where are the biggest gaps?" · "Which sites does Perplexity cite?" · "Rebuild the dashboard and publish it."

It runs on your own computer (or in a codespace) through Claude Desktop or Claude Code. The claude.ai website can't start local MCP servers.

## Tools

| Tool | What it does |
|---|---|
| `list_questions` | The numbered shopper questions for a market (UK by default), marked branded or unbranded |
| `record_answer` | Saves one app's answer to one question (app, question number, full answer with links). Uses the latest run, and says so if that run already has the answer, so you can start a new run or overwrite |
| `progress` | Answered and empty questions per app and run |
| `visibility_summary` | Mention rate, share of voice, named first, top 3, rank, leaderboard, and the brand vs its top competitor by AI and by question type |
| `gaps` | The biggest gaps vs competitors, ranked, with suggested actions |
| `ai_sources` | Which websites each AI links to |
| `brand_tone` | How each AI describes the brand when asked if it's worth the money |
| `build_dashboard` | Rebuilds `output/dashboard.html`; with `publish`, also `docs/index.html` for GitHub Pages |

Answers are saved as ordinary paste sheets in `paste/`, so everything else in AI Shelf (the CLI, the dashboard) keeps working the same way.

## Setup

Install the requirements (they include the `mcp` package):

```bash
cd AI-Shelf-Tracker
pip install -r requirements.txt
```

### Claude Code

From the project folder:

```bash
claude mcp add ai-shelf -- python -m ai_shelf.mcp_server
```

### Claude Desktop

Open **Settings → Developer → Edit Config** and add this to `claude_desktop_config.json`, with the full path to your copy of the project in both places:

```json
{
  "mcpServers": {
    "ai-shelf": {
      "command": "python",
      "args": ["-m", "ai_shelf.mcp_server"],
      "env": {
        "PYTHONPATH": "/full/path/to/AI-Shelf-Tracker",
        "AI_SHELF_HOME": "/full/path/to/AI-Shelf-Tracker"
      }
    }
  }
}
```

On Windows, use `python` or `py` and a path like `C:\\Users\\you\\AI-Shelf-Tracker`. Restart Claude Desktop; the tools appear under the tools icon.

`AI_SHELF_HOME` is the folder AI Shelf reads its `config/` from and writes `paste/`, `data/` and `output/` to. It defaults to the project folder.

## Tips

- Paste the whole answer, including source links, so `ai_sources` has something to count.
- Ask each question in a new chat in the AI app you're testing, as in [free_paste_mode.md](free_paste_mode.md).
- Start a new run when you repeat the questions: "this is run 3".
