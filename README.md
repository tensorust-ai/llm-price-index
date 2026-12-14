---
license: cc-by-4.0
pretty_name: LLM Price Index
language: [en]
tags: [llm, pricing, api, tokens, price-index, time-series]
size_categories: [10K<n<100K]
configs:
- config_name: prices
  data_files: data/prices_long.csv
- config_name: index
  data_files: data/index.csv
- config_name: changes
  data_files: data/changes.csv
- config_name: provider_moves
  data_files: data/provider_moves.csv
- config_name: tiers
  data_files: data/tiers.csv
---

# LLM Price Index

Versioned history of LLM API list prices (USD per million tokens) for 640 models across 13 providers and hosts, with a matched-model price index by capability tier. Version **2026-12-07**, 9 observations from 2026-10-23 to 2026-12-07.

Live page with charts: https://prices.tensorust.com/index

## Files

| file | rows are |
|---|---|
| `data/prices_long.csv` | one model at one observation date: input, output, cache read and batch prices, a 3:1 blended price, tier, and the provider page the price was read from |
| `data/index.csv` | one tier at one date: models listed, median and cheapest blended price, and the chained index |
| `data/changes.csv` | 662 field-level change events (added, changed: input, output, cache, batch, status, tiers) with timestamps, up to the last complete month |
| `data/provider_moves.csv` | first-party input or output price changes between consecutive observations |
| `data/tiers.csv` | the capability tier of every first-party model and the rule that assigned it |
| `data/index.json` | everything the page draws |

## Method

1. **Observations.** Every public release of the open-source [llm-prices](https://github.com/Mattbusel/llm-prices) table (each price read from the provider's own pricing page, cited in `source_url`), plus the table at each month end, reconstructed from the llm-prices Pro change log. When a day has two releases the later one is used.
2. **Blended price.** (3 x input + output) / 4, in USD per 1M tokens. Rows without both prices (embeddings, per-request tools) are left out of the index but kept in `prices_long.csv`.
3. **Tiers.** First-party models (Anthropic, OpenAI, Google, Mistral, xAI, DeepSeek, Cohere) get a tier from their lab's product line: flagship, mid or small. Specialist variants (healthcare, law, cyber, codex, search), moving aliases, embeddings and resold third-party models are excluded. The rules are 20 lines in `scripts/tiers.py`; change them and rerun to test another view.
4. **Index.** For each tier, the geometric mean of price relatives of the models listed in two consecutive observations (a chained matched-model Jevons index), base 100 at the first observation. Launches and retirements change the medians but not the index.
5. **What is not in it.** List prices only: no negotiated discounts, committed-use pricing, regional surcharges or free tiers. Dates between observations are not interpolated.

Reproduce: `python build.py` (standard library only) rebuilds every file in `data/` and the page from `raw/`.

## Updates

A new version each month. The hourly table, the current month's change log, per-model history API, webhook alerts on price moves and the cost optimizer are in [llm-prices Pro](https://prices.tensorust.com/?channel=llm-price-index).

## Citation

Tensorust LLC, *LLM Price Index*, version 2026-12-07. https://huggingface.co/datasets/tensorust/llm-price-index. CC BY 4.0.
