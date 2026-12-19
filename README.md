# AI Shelf

**Measure how brands show up when shoppers ask AI assistants for advice.**

More and more shoppers start with a question to ChatGPT, Gemini, Claude or Perplexity instead of a search box: *"What are the best polo shirt brands?"*, *"What's a good gift for my dad around £150?"*. The answer names a handful of brands and cites a few sources. If your brand isn't on that "AI shelf", you are not in the consideration set.

AI Shelf asks those questions at scale, across markets and languages, and turns the answers into a prioritised plan:

- **Which brands AI recommends**, how often, and in what order
- **Where the gaps are** by market, AI assistant and shopper intent
- **Which sources AI cites** when competitors win (the publishers to work with)
- **How AI describes the brand** when asked about it directly
- **Whether product pages give AI the structured data it needs** (schema.org Product audit)
- **What to do first**: gaps ranked by size × demand × commercial value

👉 **[See the demo dashboard](https://airgovs.github.io/AI-Shelf-Tracker/)** (fictional brands, synthetic data)
👉 **[See the Ralph Lauren UK snapshot](https://airgovs.github.io/AI-Shelf-Tracker/ralph-lauren-uk.html)** (56 real answers from Claude, ChatGPT, Perplexity and Google AI Mode, two runs, December 2026)

![Demo dashboard](docs/demo-dashboard.png)

> The demo uses **fictional brands and synthetic answers** so it can run without API keys. It is not a measurement of any real brand. Run it with your own keys for real results.

---

## Quick start

```bash
git clone https://github.com/Airgovs/AI-Shelf-Tracker.git
cd AI-Shelf-Tracker
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. See it work with demo data (no API keys needed)
python -m ai_shelf demo
# open output/dashboard_demo.html in your browser
```

### Run it for real

```bash
cp .env.example .env        # then paste in your API keys (any subset works)
python -m ai_shelf collect --dry-run          # shows how many API calls will be made
python -m ai_shelf collect --markets UK --limit 5   # small test run first
python -m ai_shelf run                        # full run: collect + analyse + dashboard
# open output/dashboard.html
```

A full run with the default settings is 56 prompts × 4 AI assistants × 2 repeats = **448 API calls**. With small, cheap models this usually costs a few pounds; check each provider's current pricing before running. Use `--markets` and `--providers` to run a subset.

### Free mode: copy and paste from the AI apps (no API keys)

```bash
python -m ai_shelf paste-sheet     # creates paste/claude.txt, chatgpt.txt, gemini.txt, perplexity.txt (UK questions)
# open each file, ask each question in that app (new chat each time), paste the answer under it, save
python -m ai_shelf import-paste    # builds the dashboard from whatever you've pasted so far
```

These are the exact answers shoppers see in the apps. See [docs/free_paste_mode.md](docs/free_paste_mode.md).

### Add the structured-data audit

1. Paste a few product page URLs per brand into `config/audit_urls.yaml` (ideally the same product type for each brand).
2. Run `python -m ai_shelf audit`, then `python -m ai_shelf analyse` and `python -m ai_shelf dashboard`.

The audit reads each site's `robots.txt`, skips anything it disallows, identifies itself and waits between requests.

### Publish the dashboard on GitHub Pages

```bash
python -m ai_shelf dashboard --publish   # copies the dashboard to docs/index.html
```

Then in your repository: **Settings → Pages → Deploy from branch → `main` / `/docs`**.

---

## How it works

```mermaid
flowchart LR
    P[Prompt library<br/>8 markets · 7 intents<br/>local languages] --> A[AI assistants<br/>ChatGPT · Gemini<br/>Claude · Perplexity]
    A --> R[(Raw answers<br/>+ cited sources)]
    R --> X[Extraction<br/>brands · position<br/>tone · domains]
    X --> M[Metrics<br/>mention rate · share of voice<br/>top-3 · by market / AI / intent]
    X --> O[Opportunity scoring<br/>gap × demand × value]
    U[Product page audit<br/>schema.org · hreflang] --> O
    M --> D[Dashboard]
    O --> D
```

| Step | File | What it does |
|---|---|---|
| Configure | `config/*.yaml` | Brands and aliases, prompts per market, AI models, scoring weights |
| Collect | `ai_shelf/collect.py`, `providers.py` | Sends each prompt to each AI assistant (with web search on) and saves answers + citations as JSONL |
| Extract | `ai_shelf/extract.py` | Finds brand mentions and their order, tags tone, pulls cited domains |
| Measure | `ai_shelf/metrics.py` | Mention rate, share of voice, top-3 rate, average position, by market / assistant / intent |
| Prioritise | `ai_shelf/opportunities.py` | Scores each market × intent gap and suggests specific actions |
| Audit | `ai_shelf/audit.py` | Checks product pages for schema.org Product fields, hreflang, canonical |
| Report | `ai_shelf/dashboard.py` | One self-contained HTML dashboard, light and dark mode |

## The metrics

| Metric | Definition |
|---|---|
| **Mention rate** | % of answers that name the brand |
| **Share of voice** | Brand's mentions ÷ all brand mentions across answers |
| **Top-3 rate** | % of answers where the brand is among the first three brands named |
| **Average position** | Average order of first mention, when named (1 = first) |
| **Citation gap** | For each cited domain, how often the target brand is named when that source is cited |
| **Priority score** | `gap (pts) × demand/5 × intent value`, per market × intent |

Headline figures use **unbranded prompts only**. A question like *"Is Ralph Lauren worth it?"* always mentions Ralph Lauren, so it would inflate visibility; branded prompts are reported separately as perception.

See [docs/methodology.md](docs/methodology.md) for the full method and its limitations.

## Customise it

- **Audit a different brand or category:** edit `config/brands.yaml` and `config/prompts.yaml`. Prompts with `{target}` are filled in with the target brand.
- **Add markets or languages:** add the market to `markets:` and write prompts the way a local shopper would ask.
- **Use real demand data:** set `demand:` per prompt from search-volume data (Google Keyword Planner, Semrush, Ahrefs).
- **Change models:** edit `config/providers.yaml`. Model names change often; update them if a call fails.

## Limitations

- API answers are close to, but not the same as, what people see in the consumer apps, which personalise by location, history and account.
- AI answers vary between runs. Use 2-3 repeats and treat differences of a few points as noise.
- Tone tagging uses a small, visible word list. It is a signal, not a sentiment model.
- Brand detection uses configured names; ambiguous names need case-sensitive aliases (see `brands.yaml`).

## Roadmap

- [ ] Track runs over time and chart the trend
- [ ] Pull real search volumes automatically for demand weighting
- [ ] Capture Google AI Overviews and shopping cards via a SERP API
- [ ] Optional LLM-based classification of how each brand is positioned (price tier, style, use case)
- [ ] Scheduled monthly runs with GitHub Actions

## Project structure

```
ai-shelf/
├── ai_shelf/            # Python package (collect, extract, metrics, audit, dashboard)
├── config/              # brands, prompts, providers, settings, audit URLs
├── data/raw/            # answers from real runs (git-ignored)
├── data/processed/      # report.json and audit results (git-ignored)
├── data/sample/         # synthetic demo data
├── docs/                # methodology, GitHub Pages dashboard
├── output/              # generated dashboards
└── tests/               # pytest suite
```

```bash
pytest     # run the tests
```

## About

Built by **YOUR NAME**: AI program manager with a background in customer acquisition, credit strategy and product strategy, focused on how AI is changing the way customers discover brands.
[LinkedIn](https://www.linkedin.com/in/YOUR-PROFILE)

This is an independent project. It is not affiliated with, or endorsed by, any brand or AI provider named in the configuration.

MIT licensed.
