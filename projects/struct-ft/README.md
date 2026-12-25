# Document to JSON with a check-and-repair loop

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Staff who retype invoices, support tickets and job posts into a system need the fields to be
right. This app pulls the fields out, checks them against rules, sends the errors back for
another try, and shows each step.

This project has no live demo at present. Run it on your own computer with the commands below.
The documents, companies and people in it are invented.

![The check and repair steps for a sample ticket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/struct-ft/docs/main.webp)

## Try it

Start the app first (see Run it).

1. Press **ticket needing 2 repair rounds**. The trace shows the first answer with its errors, then two repair rounds, ending valid.
2. Untick **repair loop** and press **Extract**. The same document stays invalid after one try.
3. Open **Eval** to see the recorded results with and without repair, and the dataset counts.
4. Open **Engine Diagnostics** to see the limits.

## Screens

| Screen | What it does |
|---|---|
| Extract | Sample documents, a box for your own, the repair switch and the step by step trace |
| Eval | Recorded results and the fine-tune dataset counts |
| About | What the project shows and what was not measured |
| Engine Diagnostics | Service status and limits |

## How the AI is kept honest

- **Answers are checked in stages.** A JSON Schema comes first. Then come rules, such as an invoice total matching its line items, and a check that the ticket category or employment type appears in the document. The limit: that last check matches text anywhere, and other wrong values can pass.
- **A failed answer goes back with its errors.** Each repair round adds the error list to the conversation, for at most 3 rounds. The limit: the conversation still holds the original document and schema.
- **The recorded numbers come from a simulator, not a model.** A rule extractor puts faults into its own answers, and its repair step copies the right value into at most two named fields each round. The results show that the loop works, not how well a model would do.
- **The dataset is checked for leaks.** Documents are split by a hash of their record number. Exact copies, shared record numbers and near copies are removed or reported. The limit: it looks for these three kinds only.

In the recorded run on 53 held-out documents, 39.6% were fully right without repair and 96.2% with it. No model was trained: there is no adapter result.

![The recorded results table and dataset counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/struct-ft/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> X[Extract loop]
  X --> R[Model router]
  R --> M[Local or hosted model]
  R --> S[Offline simulator]
  X --> V{Schema, rules, document check}
  V -->|errors| X
  G[Synthetic documents] --> D[Dataset builder]
  D --> J[(train and eval JSONL)]
  D --> H[(held-out documents)] --> E[Eval harness] --> X
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer and FastAPI |
| Checks | jsonschema and hand written rules |
| Screen | One static HTML page |
| Models | Ollama, Anthropic, OpenRouter or a gateway, with the simulator last |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder.

```bash
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8042
```

## Technical details

- **Routes:** on Auto, a local Ollama is used first when it answers, then a paid or free hosted model if its key is set, then a gateway if `LLM_GATEWAY_URL` is set, then the simulator. A local Ollama is also used when you ask for the offline route.
- **Tests:** they point Ollama at a closed port. On some machines one eval test can still take several minutes.
- **Limits:** document text up to 8,000 characters and request bodies up to 64 KB.
- **Keys:** read from the environment on the server.
- **Fine-tuning:** `run.sh` has a dataset command that rebuilds the files.
- **Not included:** training, a LoRA adapter, sign-in and stored documents.
