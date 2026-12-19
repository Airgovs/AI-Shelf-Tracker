# Methodology

## 1. The question being answered

*When a shopper asks an AI assistant for advice in our category, how often is our brand recommended, compared with competitors, and why?*

Traditional SEO measures rankings for keywords. AI assistants don't show ten blue links; they write an answer that names a few brands and cites a few sources. The equivalent of a ranking is **being named, being named early, and being described well**.

## 2. Prompt design

- **Markets and languages.** Each market has prompts written in the local language, phrased the way a local shopper would ask (e.g. *playera polo* in Mexico, *camisa polo* in Brazil), with local currency and price points.
- **Intents.** Prompts cover the main reasons people ask:
  - *Category discovery*: "best brands for men's polo shirts"
  - *Best quality / value*: "best quality for the price"
  - *Gifting*: "luxury gift for my dad around £150"
  - *Occasion*: "what to wear to a smart-casual summer wedding"
  - *Sustainability*: "most sustainable premium brands"
  - *Branded*: "brands similar to {target}", "is {target} worth it?"
- **Unbranded vs branded.** Headline metrics use unbranded prompts only. Naming the brand in the question guarantees a mention, which would overstate visibility. Branded prompts are analysed separately for perception (how the brand is described, and which competitors are offered as alternatives).
- **Repeats.** Answers vary between runs, so each prompt is asked 2 times by default (configurable).

## 3. Collection

Each prompt is sent, as a plain user message with no system prompt, to each enabled assistant through its API. Web search is turned on where the API supports it, because that is closest to the consumer experience and it returns the sources the assistant relied on. Every answer, its citations, the model version and any error are saved to `data/raw/` as JSON Lines, so any number can be traced back to the original answer.

## 4. Extraction

- **Brand mentions.** A brand is mentioned if any of its configured aliases appears, matched on word boundaries. Ambiguous names use case-sensitive aliases (e.g. "GANT" vs the French word *gant*, "BOSS" vs "boss").
- **Position.** Brands are ranked by where they are first mentioned in the answer.
- **Tone.** Sentences naming the brand are checked against a short, readable list of positive and negative descriptors in six languages. An answer is tagged positive or negative only when one side outnumbers the other. This is a transparent signal, not a sentiment model.
- **Sources.** Domains are taken from the provider's citation metadata and any URLs in the text. Google's grounding redirect links are resolved to the publisher domain using the citation title.

## 5. Metrics

| Metric | Formula |
|---|---|
| Mention rate | answers naming brand ÷ answers |
| Share of voice | brand mentions ÷ all brand mentions |
| First-mention rate | answers where brand is named first ÷ answers |
| Top-3 rate | answers where brand is in the first three named ÷ answers |
| Average position | mean first-mention position, when named |
| Citation gap | for each domain: answers citing it that also name the target ÷ answers citing it |

All metrics are also broken down by market, AI assistant and intent.

## 6. Prioritisation

For every market × intent combination:

```
gap_pp   = mention rate of the most-named competitor − mention rate of the target
score    = gap_pp × (demand / 5) × intent_value
```

- `demand` is a 1-5 score per prompt (defaults per intent in `settings.yaml`). For a real engagement, replace it with search volume or category sales data.
- `intent_value` reflects how close the shopper is to buying (gifting and "best of" questions rank higher than general sustainability questions).
- Gaps smaller than `min_gap_pp` (default 10 points) are ignored as likely noise.

Each opportunity carries rule-based actions:
1. An intent-specific content action (e.g. gift guides for gifting gaps).
2. The publishers cited in answers where competitors were named and the target was not: the PR and partnership targets.
3. A local-language content and hreflang check for non-English markets.

Fixes that apply everywhere (missing Product schema fields, missing hreflang) are listed once, above the table.

## 7. Structured-data audit

For each listed product page, the audit checks the schema.org `Product` (or `ProductGroup`) data for 12 fields that AI shopping experiences rely on: name, image, description, brand, identifier (SKU/GTIN/MPN), price, currency, availability, aggregate rating, reviews, colour and material. It also records hreflang links, canonical tag, meta description and Open Graph tags.

The crawler is deliberately polite: it checks `robots.txt`, sends an identifying user agent, waits between requests and only fetches the pages listed. Sites that block automated requests are reported as blocked rather than worked around.

## 8. Limitations and how to read the results

- **API vs app.** Consumer apps personalise answers by location, language settings, history and account. API answers are a consistent, repeatable proxy, not an exact replica.
- **Variance.** Treat differences of a few percentage points as noise, especially in small cells (one market × one intent × one assistant).
- **Snapshot.** Results reflect the models and web at the time of the run. Re-run monthly to see trends.
- **Correlation, not causation.** A missing schema field or a publisher gap is a likely cause worth testing, not proof.

## 9. How the Ralph Lauren UK snapshot was collected

The published snapshot uses the free paste-in mode rather than the APIs: the 7 UK questions were asked in the consumer apps of Claude, ChatGPT, Perplexity and Google AI Mode, and the answers (with any source links shown) were copied into `paste/`. This was done twice (run 1 and run 2), giving 56 answers. In both runs, each app received all seven questions in a single conversation rather than one question per new chat, which may favour the brand being asked about; treat the results as directional. In ChatGPT's run 1, source links were requested after the answers rather than captured with them.
