# AI Shelf

**How does a brand show up when shoppers ask AI for advice?**

More shoppers now start with a question to ChatGPT, Claude, Perplexity or Google's AI Mode: *"What are the best polo shirt brands?"*, *"What's a good gift for my dad around £150?"*. Each answer names a handful of brands and cites a few sources. If a brand isn't on that "AI shelf", it isn't in the running.

AI Shelf asks those questions, records which brands each AI recommends and in what order, which websites it cites, and how it describes the brand, then turns the answers into a dashboard and a prioritised list of opportunities.

👉 **[Live dashboard: Ralph Lauren, UK](https://airgovs.github.io/AI-Shelf-Tracker/)**

![AI Shelf dashboard for Ralph Lauren](docs/dashboard.png)

## The Ralph Lauren UK snapshot

56 answers: 7 shopper questions × 4 AIs (Claude, ChatGPT, Perplexity, Google AI Mode) × 2 runs, collected by hand in the UK in December 2026.

- **Known, but rarely recommended first.** Ralph Lauren is named in 48% of general shopping answers but listed first in only 10%. Sunspel is named in 65% and listed first in 23%.
- **Almost absent from Google's AI answers.** Google AI Mode named Ralph Lauren in 1 of 10 general shopping answers, relying instead on GQ, Vogue, John Lewis, YouTube and Google Shopping.
- **The "brand premium" story.** All four AIs say the classics are worth it on sale, but that at full price you're partly paying for the name. On "best quality for the price", Sunspel was named in 8 of 8 answers and Ralph Lauren in 1.

This is a small, directional sample: each run asked all seven questions in one chat per AI. The method scales to every market and to repeated, automated runs.

## The questions

| # | Question | Type |
|---|---|---|
| 1 | What are the best brands for men's polo shirts? | Unbranded |
| 2 | Which premium menswear brands have the best quality for the price? | Unbranded |
| 3 | What's a good luxury clothing gift for my dad, around £150? | Unbranded |
| 4 | What should I wear to a smart-casual summer wedding? Suggest some brands. | Unbranded |
| 5 | Which premium fashion brands are the most sustainable? | Unbranded |
| 6 | What are some brands similar to Ralph Lauren? | Branded |
| 7 | Is Ralph Lauren worth the money? | Branded |

**Unbranded** questions don't name the brand, so they show whether AI brings it up on its own. All visibility figures come from these. **Branded** questions always mention the brand, so they're used only for tone and for which competitors are offered as alternatives.

The prompt library (`config/prompts.yaml`) also has the same questions written for France, Germany, Spain, Italy, the UAE, Mexico and Brazil, in the local language.

## What the dashboard measures

| Measure | What it means |
|---|---|
| **Mention rate** | Share of unbranded answers that name the brand |
| **Share of voice** | The brand's share of all brand mentions |
| **Named first** | Share of unbranded answers where the brand is the first one mentioned |
| **Named in top 3** | Share of unbranded answers where the brand is among the first three mentioned |
| **By AI / by intent** | The brand against its strongest competitor for each AI and each type of question |
| **Sources each AI cites** | Which websites each AI links to, and how often |
| **Tone** | Each AI's answer to "Is [brand] worth the money?", scored positive, mixed, neutral or negative from a visible word list |
| **Opportunities** | Gaps ranked by size × demand × commercial value, with suggested actions |

Full details: [docs/methodology.md](docs/methodology.md).

## Run it yourself

```bash
git clone https://github.com/Airgovs/AI-Shelf-Tracker.git
cd AI-Shelf-Tracker
pip install -r requirements.txt
```

**Free: copy and paste from the AI apps (no API keys).**

```bash
python -m ai_shelf paste-sheet     # creates a question sheet per app in paste/
# ask each question in a new chat, paste the full answer (with links) under it, save
python -m ai_shelf import-paste    # builds output/dashboard.html from every sheet in paste/
```

Step by step: [docs/free_paste_mode.md](docs/free_paste_mode.md).

**Automated: through the AI providers' APIs** (needs API keys and credit).

```bash
cp .env.example .env               # add your keys
python -m ai_shelf collect --dry-run
python -m ai_shelf run
```

**See it work with fictional demo data:** `python -m ai_shelf demo`, which builds `output/dashboard_demo.html`.

**Use it from Claude (MCP server).** Paste an AI's answer into Claude Desktop or Claude Code and it's filed under the right question; then ask "how is Ralph Lauren doing on Google?" or "rebuild the dashboard". Setup: [docs/mcp.md](docs/mcp.md).

```bash
claude mcp add ai-shelf -- python -m ai_shelf.mcp_server
```

**Update the live page:** copy `output/dashboard.html` to `docs/index.html` and push. GitHub Pages serves the `docs/` folder.

**Audit a different brand:** edit `config/brands.yaml` (the target brand, competitors and their name variants) and `config/prompts.yaml`.

## Project structure

```
ai_shelf/       the tool: collection, paste-in mode, MCP server, brand and source extraction, metrics, dashboard
config/         brands, prompts (8 markets), AI providers, scoring settings
paste/          the answers behind the Ralph Lauren snapshot (run 1 and run 2, per AI)
docs/           live dashboard (index.html), method, paste-in and MCP guides, outreach template
tests/          pytest suite
```

## Related projects

AI visibility tracking (also called GEO, AEO or LLM SEO) is a fast-growing space. Other open-source projects worth knowing:

| Project | What it is | How AI Shelf differs |
|---|---|---|
| [Elmo](https://github.com/elmohq/elmo) | Self-hosted platform tracking mentions, citations and descriptions across ChatGPT, Claude, Perplexity, Gemini and Google AI Overviews (MIT) | Far fuller product; AI Shelf is a lightweight, file-based tool built around one case study |
| [aeo-tracker](https://dev.to/alexisa/free-open-source-aeo-tracker-our-real-score-was-33100-258i) | Node.js CLI calling the official APIs, saving raw responses, with a two-model check on competitor extraction | Similar to AI Shelf's API mode; AI Shelf adds a free copy-and-paste mode for the consumer apps |
| [GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker) | Local-first dashboard collecting answers through a paid scraping service | AI Shelf needs no paid service |
| [PromptBeacon](https://pypi.org/project/promptbeacon/) | Python library for GEO tracking | — |
| [Gego](https://github.com/AI2HU/gego) | GEO tracker in Go with MongoDB (GPL-3.0) | — |
| [StudioMeyer GEO](https://socket.dev/npm/package/mcp-geo), [DigestSEO GEO MCP](https://github.com/akzar1el/mcp-geo) | Open-source MCP servers for AI visibility checks | AI Shelf's MCP is built around recording and analysing your own answers |

Commercial tools include Profound, Peec AI, Otterly, Semrush's AI Toolkit and Ahrefs Brand Radar.

**Where AI Shelf is different:** a free copy-and-paste mode that captures exactly what shoppers see in the consumer apps (including Google AI Mode) with no keys or scraping; an opportunity score ranking gaps by size, demand and value; a word-list tone method you can read and check; and a worked, documented case study.

## Limitations

- Answers were copied from the consumer apps, which personalise by account, location and history.
- AI answers vary from run to run; small differences are noise.
- Tone uses a transparent word list, not a sentiment model; the words it found are shown on the dashboard.

## About

Built by **Ria Govila**: AI program manager with a background in customer acquisition, credit strategy and product strategy, focused on how AI is changing the way customers discover brands.

This is an independent project. It is not affiliated with, or endorsed by, any brand or AI provider it mentions.

MIT licensed.
