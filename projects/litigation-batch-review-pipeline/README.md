# Document review that survives a bad model

[![Live demo: none](https://img.shields.io/badge/live_demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/litigation-batch-review-pipeline)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A legal team has many documents to sort in a dispute, and a model doing the first pass can time out, return broken
output or quote words that are not on the page. This is the batch job around the model: it can stop and resume, and it
leaves what it cannot do for a person.

**Live demo: [none right now, source code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/litigation-batch-review-pipeline)**

The dispute, the documents and the people are invented.

![A batch run with labels, status and a trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/litigation-batch-review-pipeline/docs/main.webp)

## Try it

Start it as under Run it. The two main models are simulated with planted faults, so no key is needed.

1. Keep **Provider health** on flaky and press **1. Run the batch**. Of 46 documents, 44 are committed and 2 land in the dead letters. Click a row to see the document.
2. Press **Reset**, then **2. Crash after 20**, then **3. Resume**. The resumed run skips the 20 already committed.
3. Press **4. Run again (idempotent)**. Nothing is processed.
4. Press **5. Retry dead letters**. The two scans with no text stay there.
5. Press **7. Eval** to compare runs with guardrails on and off.

## What it does

| Part | What it does |
|---|---|
| Buttons | Run, crash, resume, repeat, retry, evaluate, try a live model and reset |
| Counters | Counts for the job, with cost and latency |
| Table | Label, status, who answered and the label an attorney gave |
| Trace | Notes on what happened to a document, and any quote |

## Why it is built this way

- **A committed result is not recomputed.** The key is the document id, its text and the prompt version. This holds within one job held in memory.
- **With guardrails on, a reply is checked.** It needs a known label, and a positive label needs a quote that is in the document. This does not show the label is right.
- **With guardrails on, the main model's positive labels get a second opinion.** A hot, privileged or responsive label is checked with the cheaper model. If the second call times out, the first answer stands.

![The eval comparing guardrails on and off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/litigation-batch-review-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Seeded documents, guardrails on] --> S[Split long ones]
  S --> P[Main model]
  P -->|fails| Q[Cheaper model]
  Q -->|fails| R[Keyword rules]
  P --> V[Reply check]
  Q --> V
  R --> V
  V -->|all rejected| X
  V --> C[Committed result]
  S -->|no text| X[Dead letters]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, one static HTML page |
| State | In memory |
| Models | Two simulated ones, keyword rules, and an optional live gateway |
| Tests | pytest, ruff, plus an eval in `evaluate.py` |

## Run it

Needs Python 3.11 or later.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open port 8140.

## Technical details

- **Splitting:** the most serious label among a document's pieces wins.
- **Live model:** set `LLM_GATEWAY_URL`, then press **6. Live model, 5 docs**. It sends the first 700 characters of each piece. Without it the page shows an error.
- **Eval:** the gate looks at the flaky run with guardrails on, and fails on low accuracy, low recall of hot documents or an accepted positive label with a quote that is not in the document. The faults are planted, so it tests the pipeline, not a model.
- **Known miss:** a disclaimer with the words "legal advice" can be called privileged by the simulated model.
- **Cost and latency:** simulated figures except for live calls, whose time is measured.
- **Not included:** no database, no sign-in, no real documents.
