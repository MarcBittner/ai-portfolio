# Caselaw Citation Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://caselaw-citation-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A drafted legal answer is useful only if the law it cites says what the answer says. This
app checks a draft sentence by sentence against the cited passage and gives a reason when
it flags one.

**Live demo: [caselaw-citation-check-demo.tanglement.dev](https://caselaw-citation-check-demo.tanglement.dev)**

The decisions, statutes and parties are invented.

![A draft with each sentence marked as supported or flagged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/caselaw-citation-check/docs/main.webp)

## Try it

1. Open the page. A draft about ending a tenancy is already checked, with "4 of 6 sentences flagged" beside it.
2. Press **Ingest this week's filings**. A table shows what was added, a duplicate, two filings held for review and which old sections were replaced.
3. Press **Check citations**. Now 5 of 6 are flagged, because the first sentence cites a replaced section.
4. Press **Draft answer**. You see the passages found and a checked draft. With a model, the wording varies.
5. Press **Run evaluation**. It shows a release gate, four search methods and the claims the checker gets wrong.

## What it does

| Part | What it does |
|---|---|
| Check a draft | Marks sentences as supported or flagged, with the reason |
| Ingest filings | Adds new files, spots duplicates and applies repeals |
| Load test | Reads 3,000 generated filings and reports the counts |
| Research a question | Finds passages in Kenya, Zambia, Malawi and Nigeria law and drafts an answer |
| Run evaluation | Scores search and checks on hand-written questions and claims |

## How the AI is kept honest

- **Code, not a model, judges the draft.** It first looks up the cited source. Limit: these comparisons have gaps and do not read meaning. "A tenant must give a landlord at least 60 days" passes for a duty that is the landlord's.
- **A repealed section is left out of the search behind a draft and flagged if cited.** Limit: a repeal is read from a header line in the new filing, not from its text.
- **A filing with no date line, or many damaged words, is held for review.** It stays out of the library. Limit: any text in the date line is accepted, other damage passes, and there is no review screen.
- **With no model set, the draft quotes up to two of the passages found.** A refused or timed out call does the same. Limit: some malformed model replies cause a server error instead.
- **Figures are compared with the source and its citation name.** Limit: section numbers are skipped, only some number words are read, and a number from the citation name passes.

![The evaluation with its release gate and missed claims](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/caselaw-citation-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Filing text files] --> I[Ingest: parse, deduplicate, repeals]
  I --> X[Search index in memory]
  B[Browser page] --> A[FastAPI app]
  A --> X
  X -.->|question and passages| M[Optional model]
  A --> C[Citation checks]
  X --> C
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Search | BM25 and NumPy vectors from TF-IDF, merged by rank |
| Page | One HTML file with inline script |
| Model | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Then open port 8080 on your machine.

```bash
cd projects/caselaw-citation-check
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m citecheck
```

Set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` to use a model.

## Technical details

- **Privacy:** there is no sign-in and drafts are not saved. With a model set, the question, up to three passages and the client's address are sent to it.
- **Data:** filings are plain text files in the package. There is no database.
- **Checks can be wrong:** a passage quoted word for word can be flagged. In the test set, two of four reversed meanings pass.
- **Eval:** 18 questions and 27 claims, written by hand for this invented library. Scores say nothing beyond it.
- **Not included:** a trained embedding model, reading of page images and real law.
