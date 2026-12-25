# Vector Search Pilot Benchmarker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vector-search-poc-benchmarker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A team trying a new search system for a prospect needs to know which setup finds the right
documents at what cost. This app measures many setups on sample documents, recommends one, and
says when the data is not ready.

**Live demo: [vector-search-poc-benchmarker.demo.tanglement.ai](https://vector-search-poc-benchmarker.demo.tanglement.ai)**

The prospects, documents and call notes are synthetic.

![A recommendation with the design table and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vector-search-poc-benchmarker/docs/main.webp)

## Try it

1. Press **1. Support knowledge base: analyze**. You see requirements read from the call notes, a profile of the documents, and risks with their sources.
2. Press **2. Generate the recommendation**. A table and chart compare 24 designs, followed by the checks on the chosen one and a script for the pilot.
3. Press **3. Retail catalog: why is it not ready?** The region field has several spellings of the same value, and the plan reads NOT READY.
4. Press **4. Apply the fix and re-run**. The before and after table shows the status and hit rate change.
5. Press **5. Show the eval** for the defect tests.

## What it does

| Part | What it does |
|---|---|
| Analyze | Reads the notes, profiles the documents and lists blocking defects and risks |
| Generate recommendation | Measures chunk size, index type and filter order, then picks a design if one passes |
| Apply the proposed fix and re-run | Applies the proposed fix in memory and compares the results |
| Eval | Plants known defects in each prospect and checks they are found |

## How the AI is kept honest

- **Rules read the requirements.** Patterns over the call notes set the values, and a default fills in where a pattern finds nothing. A model's reading is compared field by field. The limit: the patterns are narrow, so some sample notes get the default recall target, and differences within 1% count as agreement.
- **A design must meet the targets to be recommended.** It needs the recall, latency and budget from the notes, and a hit rate of at least 0.8 and close to the best. The choice is then run again. The limit: latency is timed on a small sample and says little about production.
- **A model may choose only among passing designs.** Its pick must be one of the three cheapest that pass, and its reason is checked for unknown numbers. The limit: the number check is loose and wording is not checked, so a reason can state a saving or gain that the table does not show.
- **A known defect blocks the plan.** Spelling drift in the filter field, a wrong vector size, or at least 15% copies, ignoring case and spacing, stop it being ready. The limit: it looks for these three, and the wrong vector size is a setting planted on the sample.
- **Cost is a projection.** Scan and storage prices are applied to the production document count. The limit: the price card is made up, not a vendor price list.

![A catalog blocked by inconsistent region spellings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vector-search-poc-benchmarker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Synthetic prospects]
  P --> H[Defect checks]
  A -.->|notes| M
  P --> C[Chunk and hash into vectors]
  C --> I[Index designs vs exact search]
  I --> S[Target filter and replay]
  S -.-> M[Optional model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Search | NumPy: exact scan, int8 quantisation and k-means cluster probing |
| Page | One static HTML file |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/vector-search-poc-benchmarker
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn vsbench.api:app --port 8080   # http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a gateway with a `/v1/chat/completions` route to use a model. The app sends no API key and no model name.

## Technical details

- **Privacy:** with a gateway set and the model box ticked, the call notes, or up to three passing designs, and a visitor address are sent to it.
- **Vectors:** words and word pairs hashed into 256 dimensions. This is not a semantic embedding model, so compare designs with each other, not with a real system.
- **Designs:** chunks of 40, 80 or 160 words; flat, `sq8`, `ivf25` or `ivf50` indexes; filter applied before or after the top results are cut.
- **Recall:** measured against an exact scan of the same chunks. Hit rate counts the right document in the top five.
- **Script:** the pilot script is checked for Python syntax only. It calls helpers it does not define.
- **Not included:** no real vector database, no uploads of your own documents.
