# Product Master and Cross-Reference Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://product-master-crossref-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)

A distributor can get one valve under different numbers from a manufacturer, its own system, an acquired company and a branch. This desk matches those rows into one item. Doubtful matches wait for a person.

**Live demo: [product-master-crossref-desk-demo.tanglement.dev](https://product-master-crossref-desk-demo.tanglement.dev)**

The products, companies and numbers are invented.

![The product master desk with a cross-reference lookup](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-master-crossref-desk/docs/main.webp)

## Try it

Visitors share the demo's data, so press **Reset sample data** first.

1. Press **Find golden item** with `AQ-7781`, an acquired company's number. Item GI-10001 appears with each field's winning value, the feed it came from, and its source rows.
2. Under **Match review**, press **Same item: merge** on the first card. The **Golden items** count drops by one.
3. Under **Classify and enrich**, press **Suggest with AI** on the card for `PRV 3/4 BRS FIP 25-75 ADJ`. The suggestion says who answered.
4. In the list on that card choose `Plumbing > Valves > Pressure reducing valves`, then press **Accept category**. The **No category** count drops by one.
5. Under **Golden catalog**, press GI-10025. Type `Mechanical joint` in the "Missing connection" box and press "Save connection". **Required fields filled** rises to 100%.

## What it does

Counters at the top follow your decisions.

| Part | What it does |
|---|---|
| Cross-reference lookup | Takes a source SKU, manufacturer part number, item id or the item's winning UPC. Offers a CSV download |
| Match review | Shows doubtful pairs to merge or keep apart, with precision and recall below |
| Classify and enrich | Takes a suggestion and your choice for items with no category. Runs the model evaluation |
| Golden catalog | Shows items as Ready or Held, each item's source rows, fields to fill and the survivorship SQL |

## How the AI is kept honest

- **A pair of rows merges on its own only with a shared valid UPC, or a shared maker and part number.** Two blank part numbers from one maker count as shared. A difference in size or material keeps that pair from merging on its own. This compares two rows at a time, so a third row that matches both can still join them. A size the parser does not read is not compared.
- **A suggestion changes no item until a category is accepted.** Model and keyword guess only propose. The list comes preset to the proposal, so read it before you accept.
- **A model attribute is kept only if its text is in a source description.** It must also pass an allowed-value check. For size, a plain number passes, so "25" taken from "25-75" would become 25 in. An unknown category name is replaced by a keyword guess.
- **With no model set, you get a labelled keyword guess.** The same happens when the endpoint refuses the connection. The guess is weak: without a model it misses half of the evaluation lines. The score line still begins "Model", so check the "Answered by" column.
- **Matching is scored on screen against known answers.** Each sample row carries its true item, and the page counts wrong merges and true pairs found. The figures describe this small invented sample only.

![A category suggestion on the desk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-master-crossref-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[(Decisions in memory)]
  A --> C[Matching and clustering]
  A --> I[Suggestions and checks]
  D[Sample feed rows] --> C
  R[Taxonomy and parsing rules] --> A
  R --> C
  R --> I
  C --> S[(DuckDB survivorship query)]
  I -.optional.-> L[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI, Uvicorn, Pydantic |
| Survivorship | One DuckDB SQL query with a feed priority per field; ties go to the longer value |
| Screen | One page of plain HTML with inline script |
| Model | Optional chat-completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn prodmaster.api:app --port 8000
```

Open http://localhost:8000. To use a model, set `LLM_GATEWAY_URL` to its base address before starting. The app calls `/v1/chat/completions` there and sends no key and no model name.

## Technical details

- **Privacy:** a suggestion or evaluation sends item descriptions to the model endpoint, if one is set. It also sends a visitor id, taken from `X-Forwarded-For` when present, often the visitor's IP address.
- **Docker:** the Dockerfile sets a default model endpoint, so a container calls it unless you override `LLM_GATEWAY_URL`.
- **State:** decisions, categories, suggestions and filled fields live in memory, shared by visitors. A restart or **Reset sample data** clears them.
- **Limits:** no sign-in. "Ready" is only a status.
- **Model replies:** some malformed replies, such as a category sent as a list, make the suggestion request fail.
- **Evaluation:** a run is refused if the last accepted run started under ten seconds earlier.
- **Data:** supplier rows and a small taxonomy are written into the code.
