# Governed matter retrieval for AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://governed-matter-retrieval-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite FTS5](https://img.shields.io/badge/SQLite-FTS5-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/fts5.html)
![potion-base-8M](https://img.shields.io/badge/embeddings-potion--base--8M-6b4fbb)

A legal team wants AI agents to search the documents in a lawsuit. An agent must not read
privileged advice it has no right to, quote a replaced document, or pick up personal details.
This app is the retrieval layer that sits in front of the agent and controls that.

**Live demo: [governed-matter-retrieval-demo.tanglement.dev](https://governed-matter-retrieval-demo.tanglement.dev)**

The matter, people, companies and documents are all invented.

![Passages retrieved for a question about a cracked seal, each with its source and ranking](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-matter-retrieval/docs/ask.webp)

## Try it

1. On **Ask the matter**, press `What exposure did counsel see in the Northfield shipment?`. The first passage is a privileged memo, `MEM-007`.
2. Set **Agent acts for** to `Agent for a contract reviewer` and press **Retrieve**. The memo is gone, and the line above the results says how many documents were withheld.
3. Switch back to the review attorney and press `Which serial numbers need the retrofit?`. Bulletin revision A is flagged: its source holds a newer delivery.
4. Open **Sources and lineage** and press **Ingest the late delivery**. Ask again on **Ask the matter**. Revision B replaces revision A.
5. Open **Check a draft** and press **Check draft**. Two of the four sentences are marked not supported. Then open **Audit trail** and press **Edit a copy of the first entry**.

## Screens

| Screen | What it does |
|---|---|
| Ask the matter | Ranked passages with source, custodian, date, chunk, content hash and ranking |
| Sources and lineage | Documents this role may read, what was redacted, rows rejected by the data contract |
| Release gate | Pass or fail checks, and a table of chunking and retrieval trade-offs |
| Check a draft | Each sentence of an agent's draft against the document it cites |
| Audit trail | Your requests as a hash chain |

## Why it is built this way

- **Permissions are applied before results are returned.** Passages outside the role are dropped before ranks are combined, and entity links are followed only through readable documents. Limit: keyword term weights are computed over the whole index.
- **Identifiers are redacted before indexing.** Email addresses, US phone numbers, social security numbers, payment cards and labelled birth dates are replaced before chunking and embedding. Limit: these are patterns, so names and addresses stay.
- **A contract decides what gets in.** A YAML file lists required fields and allowed values. A row that fails, or repeats another row's text, is quarantined with the reason. Limit: it checks shape, not truth.
- **Retrieval settings are chosen by measurement.** A gate file sets the thresholds, and tests fail when it fails. Keyword search alone scores about the same as the served setting on these 18 questions, which are too few to separate them.
- **A draft is checked against its citations.** A sentence fails without a readable, current source, with a figure the source lacks, or with mostly different wording. Limit: a reworded false statement that reuses the source's words passes.

![Release gate results and the retrieval trade-off table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-matter-retrieval/docs/gate.webp)

## Architecture

```mermaid
flowchart LR
  S[Source documents] --> C{Data contract}
  C -->|fails| Q[Quarantine]
  C -->|passes| R[Redact and chunk]
  R --> D[(SQLite: documents, chunks, FTS5, entity mentions)]
  R --> V[Embedding vectors]
  U[Question and role] --> P[Permission filter]
  D --> P
  V --> P
  P --> F[BM25, vector and entity-link ranks, fused]
  F --> A[Passages with lineage]
  A --> L[Hash-chained audit log]
```

The agent's memory is shown in four parts under the results: this request's passages
(working), your earlier questions (episodic), linked entities (semantic) and the role's
rules (procedural).

## Stack

| Part | Choice |
|---|---|
| Service | Python 3.11, FastAPI |
| Keyword search | SQLite FTS5, BM25 |
| Vector search | `potion-base-8M` static embeddings through model2vec, cosine in NumPy |
| Graph | Entity mentions in a SQL table, one hop through shared parts and records |
| Fusion | Reciprocal rank fusion |
| Contracts | YAML |
| Page | Plain HTML and JavaScript |

## Run it

Needs Python 3.11 or newer. The first start downloads the embedding model.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
uvicorn matter_retrieval.api:app --port 8000
```

## Technical details

- **Data:** one matter of synthetic documents plus one document from a second client, which no role here may read. A second bulletin arrives as a late delivery.
- **Storage:** both indexes live in memory and are rebuilt at start. There is no vector database; NumPy scans the vectors, which suits a corpus this small.
- **Audit:** kept in memory, per browser tab, for the last 50 requests. A restart clears it. The hash chain shows edits to a stored entry, not removal of the whole log.
- **Privacy:** questions you type stay in that in-memory log. No language model is called, so nothing is sent to an outside service.
- **Roles:** chosen from a list to make the walls visible. There is no sign-in.
- **Tests:** access walls in every mode, quarantine, redaction, supersession, the release gate, the draft checker and the audit chain.
- **Not included:** answer generation, a separate graph database, streaming ingestion and a warehouse connector.
