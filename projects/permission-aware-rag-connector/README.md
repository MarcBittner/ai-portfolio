# Permission-aware RAG connector

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://permission-aware-rag-connector.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company wants an assistant that answers from its own files. The risk is that it tells
someone about a file they are not allowed to open. This app searches only the records
the signed-in person may read, and refuses when the sign-in or the permission list is not
trustworthy.

**Live demo: [permission-aware-rag-connector.demo.tanglement.ai](https://permission-aware-rag-connector.demo.tanglement.ai)**

All records are invented.

![The page after a question, with the answer and the record it cites](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permission-aware-rag-connector/docs/main.webp)

## Try it

1. Press **Propose mapping**. You see which field is the id, the text and the access list. Press **Try a plausible but wrong mapping**: a "who viewed this" field is offered as the access list, and it is blocked.
2. Choose Ana and the Harbor Rail trade question, then press **Ask**. The answer cites record C-17. Choose Dev and ask again: the reply says nothing was found in anything you have access to.
3. Under **Break something**, choose the edited token, the expired token or the stopped source sync, then press **Ask**. Each one is refused before any search.
4. Press **Show log**, then **Edit one entry (on a copy) and re-check**. The page reports where the chain breaks.
5. Press **Run acceptance**, then **Run with the permission filter removed**. The first run is accepted and the second is rejected.

## What it does

| Part | What it does |
|---|---|
| Connect a source | Checks a field mapping for one of three exports |
| Ask as different people | Answers a question as one of four users |
| Audit log | Shows recent decisions and checks the chain |
| Acceptance run | Asks listed questions as each user and tries failures |
| Hand it over | Shows the install files and runbook |

## Why it is built this way

- **Permissions are applied before search.** Records whose groups do not match the token are removed first, then ranking runs on what is left. The limit: this covers questions only. The mapping request returns the text of each accepted record to any visitor, with no sign-in.
- **A proposed mapping must pass checks.** Its five fields must exist, ids must be unique and access lists may hold only known directory groups. The limit: a mapping that swaps title and text passes, and the search index is built at start from name-matching rules, not from your proposal.
- **A model answer is checked against its records.** It must cite a retrieved record. After commas are dropped, a run of plain digits found nowhere in those records gets the answer thrown away. The limit: a number written as a word passes, and the meaning is not checked.
- **A bad token or a stale permission list stops the question.** A changed, expired or malformed token is refused, and so is a list older than 15 minutes. The limit: the token signer stands in for an identity provider, and the list's age is a value the request sends.
- **The log stores no question or record text.** It keeps the user, or "unverified" for a refused token, a short hash of the question, record ids, the verdict, counts and timing, each entry chained to the one before. The limit: a guessed question can be matched to the hash, and removing the newest entries is not detected.

![The acceptance table with the permission filter removed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/permission-aware-rag-connector/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Signed token] --> V{Valid and fresh?}
  V -- no --> R[Refusal]
  V -- yes --> F[Keep readable records]
  F --> S[Rank by shared words]
  S --> A[Sentence from the record]
  A -. gateway set .-> M[Model answer, checked]
  X[Three exports] --> C[Mapping checks, redaction, quarantine] --> F
  V --> L[Chained audit log]
  F --> L
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI and Uvicorn |
| Page | One static HTML file |
| Data | Records in memory, no database |
| Model | Optional, through a chat completions gateway |

## Run it

Needs Python 3.11 or later.

```
pip install -e .[dev]
python -m ragconnector.evals
pytest -q
uvicorn ragconnector.api:app --port 8080
```

Open http://localhost:8080.

Set `LLM_GATEWAY_URL` for a model. Without it, mappings come from name-matching rules and answers quote a sentence from the best record.

## Technical details

- **Privacy.** Some `sk-` keys and some numbers written as 000-00-0000 are replaced in titles and text before indexing.
- **Left out.** A record with no access list, or one matching a narrow pattern such as "ignore previous instructions" on one line, is not indexed.
- **Search.** Shared words, weighted by rarity. No embeddings.
- **Limits.** The audit log lives in memory in one process and keeps the last 200 entries. The demo lets you pick any user. The install files have not been run here.
- **Hosted model.** It can be slow. When its answer fails a check or the request times out, you see a sentence from the record. Some faulty gateway replies make the question fail.
