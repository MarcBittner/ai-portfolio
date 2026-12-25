# Supplier Security Evidence Checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vendor-evidence-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that buys software has to check each supplier's security, and the proof arrives as
reports, scans, spreadsheets and web pages. This app reads them, answers six security
questions and quotes the words it relied on.

**Live demo: [vendor-evidence-pipeline.demo.tanglement.ai](https://vendor-evidence-pipeline.demo.tanglement.ai)**

The supplier and its documents are invented.

![Six findings, each with its quoted sentence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-evidence-pipeline/docs/main.webp)

## Try it

1. Tick **Queue delivers one message twice** and press **Run pipeline**. The repeat shows as skipped duplicate, and the damaged continuity plan reaches the dead-letter queue after 3 attempts.
2. Set **Providers** to **Bedrock throttled** and press **Run assessment**. The OpenAI stand-in answers. Restore test reads "No evidence", because its file never got in.
3. Press **Replace with the corrected file and redrive**, then **Run assessment**. Restore test turns "Met".
4. Choose **Skip OCR to save cost** and press **Run evaluation**. On the live demo it is blocked, because the scanned letter can no longer be read.
5. Press **Reset**, **Run pipeline**, set **Providers** to **All healthy** and **Budget** to **$0.001 (tight)**, then **Run assessment**. Questions the budget cannot cover read "Not run".

## What it does

| Part | What it does |
|---|---|
| Ingest the evidence | Parses files by type and logs each message; you can add your own file |
| Run the assessment | Six questions, each with a status, any quoted words and a cost |
| Gate a pipeline change | Scores a changed pipeline against the expected answers |
| Trace | Timed steps of ingestion and assessment |

## How the AI is kept honest

- **A real model never changes a finding.** **Ask a real model** sends retrieved text to a gateway and shows the result in a note. The limit: the findings come from pattern rules, which can misread. "Subprocessors are not listed: we will not say what is hosted in which country." reads as met.
- **A real reply is checked before it passes.** It must hold JSON with one of three statuses, and a "met" or "gap" reply must quote at least 12 characters found in the retrieved text. The limit: the status is not checked against the quote.
- **The budget is checked before a stand-in call.** The app prices the call at the dearest of three list prices first. The limit: no money is spent, and **Ask a real model** is not counted.
- **A weaker pipeline is blocked.** A candidate ships only if it gets at least as many of the six answers right as the current one. The limit: it compares counts, not which answers changed.

![A pipeline change blocked because an answer was lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-evidence-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Files] --> Q[In-memory queue with retries]
  Q --> P[Parse and chunk]
  Q -->|3 failures| D[Dead-letter list]
  P --> I[In-memory vector index]
  I --> R[Pattern rules read the answer]
  R --> L[LiteLLM router, stand-in providers]
  L --> A[Findings]
  I -->|Ask a real model| G[Model gateway]
  G --> C[Shape and quote check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI |
| Parsing | pypdf, Tesseract, openpyxl, standard library HTML parser |
| Model routing | LiteLLM Router |
| Tracing | OpenTelemetry |
| Infrastructure file | Terraform for queues, a worker mapping and an alarm |

## Run it

Needs Python 3.11 or newer. The scanned letter also needs Tesseract installed.

```bash
pip install -e ".[dev]"
python -m vendorpipe      # http://127.0.0.1:8080
pytest -q
```

Set `LLM_GATEWAY_URL` to use **Ask a real model**.

## Technical details

- **Providers.** Three deployments are named for Amazon Bedrock, OpenAI and Google Vertex AI. They are stand-ins inside the app, and no cloud account is called. Token counts and list prices come from LiteLLM.
- **Retrieval.** Hashed word counts stand in for an embedding model. The queue and index are in memory.
- **Duplicates.** A file whose name and content were already processed is skipped, even if another version was indexed in between.
- **Failures.** A parse error fails one message; it is retried until the third receive, then set aside.
- **Uploads.** `.pdf`, `.xlsx`, `.html`, `.htm` or `.txt`, up to 1 MB, three extra files. File names are limited to letters, digits, underscores, spaces, dots and dashes, and to a short length. A PDF over 10 pages fails.
- **Privacy.** Data is held in memory per browser session; past 40, the least recently used is dropped. **Ask a real model** sends retrieved passages with file names (including your uploads) and your session id to the gateway.
- **Terraform.** [infra/queue.tf](infra/queue.tf) is not used by the running app.
- **Not included.** Sign-in, stored data and a real embedding model.
