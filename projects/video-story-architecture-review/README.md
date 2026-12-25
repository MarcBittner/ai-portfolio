# Architecture Review of a Video App Plan, With Cited Pages

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://video-story-architecture-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A founder without a technical background has a pile of plans, price sheets and proposals for
a youth sports video product. This app reads them and says what to buy or build, where the
child privacy gaps are and what to push back on, with the page behind each extracted fact.

**Live demo: [video-story-architecture-review.demo.tanglement.ai](https://video-story-architecture-review.demo.tanglement.ai)**

The company and its documents are invented.

![The advice tab with its top findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/video-story-architecture-review/docs/main.webp)

## Try it

1. Press **1. Extract the facts**. Press a row with a value to see the quoted words on their page. The agency price reads not found, because the latest change order is smudged.
2. Press **2. See the advice**. The top findings appear. Change **Pilots** and press **Recalculate** and the monthly costs of rendering, voice and recognition move.
3. Press **3. Ask what the documents never say**. The question about a Definition of Done gets no answer and goes to the review queue.
4. Press **4. Run the eval gate**, then **Break it: no OCR repair**. The gate reads BLOCKED.

## Screens

| Screen | What it does |
|---|---|
| Facts | Terms read from the documents, with their source page |
| Advice | Build or buy, a privacy screen, an agency scorecard and a camera network check |
| Ask | A question box that can answer not found |
| Review queue | Open terms, questions and scanned values, with approve, confirm and correct actions |
| Advisor memo | A draft summary, from a template or a model |
| Eval | Recall and false positives by document type |

## How the AI is kept honest

- **An extracted value must match its page.** The quoted words are checked at their stated position before a value is kept. The limit: a pattern can read the right words for the wrong reason.
- **A model answer must quote the page.** It is used only if the quoted words are found on a page. The limit: its number check is a loose digit match, and number words are not checked.
- **A correction must cite a page.** It names an existing document and page and goes into a hash-chained log. The limit: the app does not check that the value is on that page.

![The eval gate blocking a pipeline without OCR repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/video-story-architecture-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Documents and scans] --> S[Scan repair and redaction]
  S --> I[Keyword and hashed-vector search]
  I --> T[Pattern read and quote check]
  T --> A[Advice rules]
  T -->|missing or unreadable| Q[Review queue in SQLite]
  Q -->|correction| A
  A --> M[Memo template or model]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Store | SQLite, in memory by default |
| Page | One static HTML file |
| Model | Optional gateway set by `LLM_GATEWAY_URL` |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
./run.sh setup
./run.sh serve      # http://127.0.0.1:8010
./run.sh eval       # regression gate, offline
./run.sh test
```

## Technical details

- **Cost model.** A custom build is spread over 24 months. Without a build estimate, only the bought option is costed.
- **Privacy screen.** Screening questions drawn from two United States child and student privacy laws. It is a screening aid, not legal advice.
- **Redaction.** Before indexing, patterns remove some written forms of social security numbers, phone numbers, email addresses and dates written as two, two and four digits with slashes.
- **Sessions.** By default the queue and log are lost on restart.
- **Free-text questions.** Without a known term, the best sentence is returned only when it covers 80% of the weighted question words.
- **Memo.** A model summary with new digits is rejected. Numbers written as words pass.
- **Not included.** Uploading your own documents, sign-in and a real OCR engine: the scans are simulated text grids.
