# Occasion wear search

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://occasion-wear-search.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A shopper asks for "a romantic dress for a beach wedding in Ibiza" and wants pieces to buy,
not items that happen to share a word. The shop team changes the ranking often and needs to
see whether results got worse. This demo does both.

**Live demo: [occasion-wear-search.demo.tanglement.ai](https://occasion-wear-search.demo.tanglement.ai)**

All products, brands, stores and shoppers are invented.

![Search results for a beach wedding dress, each card showing why it ranked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/occasion-wear-search/docs/main.webp)

## Try it

1. The page opens on the beach wedding search. The "also searching" chip shows words added for the occasion, and the bar on each card shows why it ranked.
2. Set **Shopper** to **Dee: buys for nights out**. A purchase history appears, and Velvet Party Slip enters the results.
3. Type `cheaper` in **Refine, as you would tell a stylist** and press **Refine**. After a few seconds an "up to $189" chip appears and the six dresses are within it.
4. Drag **Store boost** to 0.60 and press **Check relevance**. It reads "Gate failed": pushing one store costs more relevance than allowed.
5. Press a query in the table to see its results with your settings.

## What it does

| Part | What it does |
|---|---|
| Search | Ranks up to six items for a described look |
| Shopper and sliders | Mixes keyword and meaning scores, shopper taste, brand variety and a store boost |
| Refine | Adds a follow-up such as cheaper, no heels or in black |
| Check relevance | Scores your ranking settings on 20 labelled queries against the baseline |
| Stylist note | A model is asked for two sentences about the top items |
| Complete the look | Suggests up to three other pieces to go with the top result |

## Why it is built this way

- **Scores are shown in parts.** A part at zero is left out. Keyword search finds exact words and meaning search finds paraphrases. At the default settings the mix scores no higher than either one alone, and the report shows it.
- **Limits are filters, not hints.** A price limit, a colour or "no lace" removes items before ranking. Only phrasings the parser knows are read, and Complete the look keeps the exclusions but not the price or colour.
- **A ranking change is measured before it is trusted.** The check says "Gate failed" when the rounded relevance score drops by more than 0.02. It reports and does not block, and shopper taste is left out.
- **The model's note is checked by code.** It looks for a shown item's name, for other catalog names spelled exactly, and for dollar amounts with a $ sign that no shown item has. Other spellings or price forms get through. A note that fails is replaced by a template.

![The relevance report after boosting one store](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/occasion-wear-search/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> P[Query parser] --> S[Filters and ranking]
  C[Catalog file] --> S
  E[MiniLM embeddings] --> S
  A --> Q[Relevance report] --> S
  A --> M[Model gateway] --> K[Note check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Ranking | BM25 written here, all-MiniLM-L6-v2 as quantized ONNX on CPU, NumPy |
| Page | Static HTML, CSS and one script |
| Model | A gateway set by `LLM_GATEWAY_URL`, with a shared default |
| Tests | pytest with the real embedding model |

## Run it

Needs Python 3.11 or newer. The first run downloads the embedding model.

```bash
cd projects/occasion-wear-search
pip install -e '.[dev]'
pytest -q
uvicorn outfitsearch.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Catalog.** 68 items. The labels used for scoring are set by hand and are not part of the text the rankers read.
- **Query.** A short table of occasion words adds terms such as beach or ceremony.
- **Taste.** Similarity to the shopper's past items plus brand affinity. Variety is a penalty for repeating a brand.
- **Evaluation.** NDCG@6, brand variety, share of the catalog shown and latency. The numbers describe this invented catalog only.
- **Privacy.** Pressing **Write a stylist note** sends the query and the top three items to the model gateway. Without `LLM_GATEWAY_URL` it goes to a shared public one.
- **Not included.** Images, a trained recommender, a vector database, accounts.
