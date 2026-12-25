# Synthetic Data Generator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://synth-data.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Teams need realistic rows to test software without copying real customer records.
This app makes invented data from a list of fields, and the same seed gives the same rows again.

**Live demo: [synth-data.demo.tanglement.ai](https://synth-data.demo.tanglement.ai)**

The rows are generated from word lists in the code, not from real records.

![A generated table of invented users](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/synth-data/docs/main.webp)

## Try it

1. Press **Users, 10 rows**. The schema is filled in and a table of rows appears.
2. Press **Generate** again. The rows are the same.
3. Press **Download CSV** to save them, or **Copy JSON** to copy them.
4. Press **Transactions, 25 rows** to switch to payments data.

## What it does

| Part | What it does |
|---|---|
| Preset schemas | Users, transactions and support tickets |
| Schema | Takes your fields as JSON, each with a name and a type |
| Preview and export | Shows the rows, copies them as JSON or CSV and downloads CSV |
| Text fields | Fills fields of type `llm` from a description, using a model when one is reachable |
| Settings | Sets defaults, the theme and a routing preference |

## How the AI is kept honest

- **A model only fills `llm` fields.** Other types come from seeded Python code with no model call. The limit: `llm` text is written by a model and may contain anything.
- **The same request gives the same rows.** This covers the same fields, row count and seed on the same version, without a model filling text.
- **Email and phone types use reserved ranges.** Emails end in example domains, and phone numbers use the 555-01 block.
- **A short server reply is not used.** If the server's own model call returns too few values or no list, the column keeps generated sentences. Other broken replies can end in an error, and values are not checked.

![A custom schema with its rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/synth-data/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI routes]
  A --> G[Seeded generators]
  A --> R[Model router]
  R -. optional .-> M[Gateway or model provider]
  B -. optional .-> L[Ollama on your machine]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, one HTML page with no build step |
| Validation | Pydantic |
| Model | Optional: Ollama, Anthropic, OpenAI, OpenRouter or a gateway |
| Storage | No database |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/synth-data
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8006.

## Technical details

**API.** `POST /generate` takes a preset or a list of fields, and returns JSON or CSV. It refuses more than 1,000 rows. `GET /types` lists the field types and `GET /schemas` the presets.

**Model routing.** With no key, gateway or local model, `llm` fields keep their placeholder sentences. Keys are read from the server's environment.

**Browser model.** If your browser can reach Ollama on your machine, the page can ask it for the text and send the values to the server, which uses them as given.

**Privacy.** The app has no database. A description you write for an `llm` field may be sent to a model provider. Do not put private data in it.

**Tests.** The files in `tests/` cover the generators, the API, the reserved contact ranges, secret leaks in responses and the gateway path.

**Not included.** No relations between tables, no statistical copy of a real data set and no scheduled exports.
