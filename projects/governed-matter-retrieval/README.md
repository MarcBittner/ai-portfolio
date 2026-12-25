# Governed matter retrieval for AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://governed-matter-retrieval-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/fts5.html)
[![model2vec](https://img.shields.io/badge/embeddings-model2vec-6b4fbb)](https://pypi.org/project/model2vec/)

A legal team wants AI agents to search the documents in a lawsuit without reading advice they
have no right to, quoting a replaced document or picking up personal details.
This app is the retrieval layer in front of the agent.

**Live demo: [governed-matter-retrieval-demo.tanglement.dev](https://governed-matter-retrieval-demo.tanglement.dev)**

The matter, people, companies and documents are all invented.

![Passages retrieved for a question, each with its source and ranking](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-matter-retrieval/docs/main.webp)

## Try it

1. Set **Retrieval** to **Keyword (BM25)**, then press **What exposure did counsel see in the Northfield shipment?** The first passage is a privileged memo, MEM-007.
2. Set **Agent acts for** to **Agent for a contract reviewer** and press **Retrieve**. The memo is gone.
3. Switch back to the review attorney and press **Which serial numbers need the retrofit?** Bulletin revision A is flagged: its source holds a newer delivery.
4. Open **Sources and lineage** and press **Ingest the late delivery**. Retrieve again on **Ask the matter**. Revision B replaces revision A.
5. Open **Check a draft** and press **Check draft**: two of the four sentences are not supported. Then open **Audit trail** and press **Edit a copy of the first entry**.

## Screens

| Screen | What it does |
|---|---|
| Ask the matter | Up to five passages with source, custodian, date, content hash and ranking |
| Sources and lineage | Documents this role may read, what was redacted, and, for the review attorney, rows the data contract rejected |
| Release gate | Five checks, and a table of chunking and retrieval trade-offs |
| Check a draft | Each sentence of a draft against the document it cites |
| Audit trail | Your searches and draft checks as a hash chain |

## Why it is built this way

- **Permissions are applied before results are returned.** Passages outside the role are dropped before ranks are combined, and entity links are followed through readable documents. The limit: there is no sign-in, so you pick the role from a list, and keyword weights come from the whole index.
- **Document text goes through redaction patterns before indexing.** They target email addresses, phone numbers, social security numbers, card numbers and labelled birth dates. The limit: they miss many spellings, and names and titles stay.
- **A contract decides what gets in.** A YAML file lists required fields and allowed values. A row with a missing field, an unlisted value, date text that is not an ISO date or the text of an accepted row is quarantined with the reason. The limit: it checks shape, not truth.
- **A draft is checked against its citations.** The check looks at the cited documents, the digit figures and the shared wording. The limit: it can miss a bad sentence, and it can pass a true one with "not" added.
- **An edited log entry is detected.** Each entry holds the hash of the one before. The limit: a rewritten chain passes, and old requests and idle tabs drop out of memory.

![The release gate and the retrieval trade-off table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-matter-retrieval/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Source documents] --> C{Data contract}
  C -->|fails| Q[Quarantine]
  C -->|passes| R[Redact and chunk]
  R --> D[(SQLite: documents, chunks, FTS5, mentions)]
  R --> V[Embedding vectors]
  U[Question and role] --> P[Permission filter]
  D --> P
  V --> P
  P --> F[Keyword, vector and entity ranks, fused]
  F --> A[Passages with their source]
  A --> L[Hash-chained audit log]
```

## Stack

| Part | Choice |
|---|---|
| Service | Python 3.11 or newer, FastAPI, Uvicorn |
| Keyword search | SQLite FTS5, BM25 |
| Vector search | `potion-base-8M` embeddings through model2vec, cosine in NumPy |
| Entity links | A SQL table of mentions, one hop through shared parts and records |
| Contracts | YAML |
| Page | HTML and JavaScript, no framework |

## Run it

Needs Python 3.11 or newer. The embedding model is downloaded on first use.

```bash
cd projects/governed-matter-retrieval
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn matter_retrieval.api:app --port 8000   # http://127.0.0.1:8000
```

## Technical details

- **Data:** one matter of invented documents, plus one from another client that the three roles cannot read. A second bulletin arrives as a late delivery.
- **Storage:** both indexes live in memory. There is no vector database.
- **Privacy:** typed questions stay in the in-memory log. The code calls no language model.
- **Release gate:** it scores 18 labelled questions against thresholds in a YAML file, and a test fails when it fails. That is too few to compare search modes with confidence.
- **Not included:** answer generation, a graph database, streaming ingestion and a warehouse connector.
