# Can company search still show a moved person's old files?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://moved-staff-search-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

Someone moves to another team and loses access to the old team's files. A company search keeps its own copy of who may open each file, so it can go on showing them. This page tests that copy with 30 questions, then updates it and tests again.

**Live demo: [moved-staff-search-check-demo.tanglement.dev](https://moved-staff-search-check-demo.tanglement.dev)**

The company, its five people and its 40 files are made up.

![Test results before and after a move, with the closed files still shown listed by name](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/moved-staff-search-check/docs/screenshot.png)

## Try it

1. Leave **The change** on *Ana moves from Finance to Sales* and press **Ask the 30 questions as Ana**. Before the move: 30 of 30 right. After it: 6 of 30, and 12 closed Finance files are listed by name.
2. Press **Bring the readers up to date**. A third result shows 30 of 30 and no closed file.
3. Open **The 30 questions and what Ana got**. Each has a mark, a sentence and its file.
4. Press **Reset sample data**, choose *The Finance pay review is no longer shared with Ana* and ask again. One file is still shown until you update.

## What it does

| Part | What it does |
|---|---|
| The change | Changes who may read files in the made-up file share |
| 30 questions | Searches as Ana and marks each result |
| Bring the readers up to date | Imports the changed files, asks again |
| The same setup on Google Cloud | Terraform, import file and request |
| The made-up company | Every file and its readers |

A question goes right when its sentence comes from the right file and holds the expected fact. Where Ana may not open that file, it goes right when the file is not shown. "Closed files shown" counts the files in the top three results of any question that she may no longer open.

## Who runs it this way

Google's search for company data stores the readers with each document, in a field called `acl_info`. Pages opened on 31 December 2026:

- [Set up data source access control](https://docs.cloud.google.com/generative-ai-app-builder/docs/data-source-access-control): readers are users or groups, at most 3000 per document. Access control is chosen when the data store is created and was marked Preview.
- [Refresh data](https://docs.cloud.google.com/generative-ai-app-builder/docs/refresh-data): unstructured data is refreshed by importing it again. An incremental import replaces documents that have the same id.

That a changed reader list reaches the search through such an import is my reading of the two pages together. Neither says it in one sentence. Neither says when group membership is looked up, so team files here name people one by one.

## Why it is built this way

- **The search reads only its own copy.** It filters on the `acl_info` imported earlier. The file share can change and nothing here moves until an import.
- **The update goes through the import file.** The app writes JSON lines, then reads those same lines back into the index. A test leaves one line out and that file stays open.
- **The marking does not trust the search.** Results are checked against the file share, not the index.
- **A real ranking library finds the files.** rank-bm25 scores by shared words. Files you may not read are dropped before the top three are taken.
- **No AI writes anything.** Every answer is a sentence copied from a file.

![The 30 questions with a mark and the sentence each search returned](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/moved-staff-search-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI]
  A --> S[File share: who may read now]
  A --> L[Import lines for changed files]
  L --> I[Search copy of readers]
  I --> R[BM25 search, filtered]
  R --> M[Mark against the file share]
  S --> M
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript without a build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Search | rank-bm25 |
| Cloud setup | Terraform with the Google provider, not applied |
| Tests | pytest, ruff, `terraform validate` when Terraform is installed |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/moved-staff-search-check
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m companysearch
```

Then open http://localhost:8080. `python -m companysearch export out` writes the 40 files and `metadata.jsonl` for a Cloud Storage bucket.

## Technical details

- **Privacy:** the page takes no typed text and no sign-in, and the server keeps no visitor state.
- **Limits:** the 30 questions share words with their files, so the full score says little about search quality. The cloud setup has not been run against a real project.
- **Data and tests:** `company.json` holds the made-up company. Tests cover both changes, the update and a missing import line.
- **Assumptions:** the file share is up to date, and Google Identity tells the search who is asking.
- **Left out:** a chat box, a model, automatic syncing, connectors and cost figures.
- **Main choice:** name readers person by person. Naming a group per team would mean fewer files to import after a move, but rests on group lookup the pages above do not describe.
- **At ten times the size:** 400 files still fit in memory. Long reader lists approach the limit of 3000, and imports should be driven by a change feed.
- **Personal data:** this demo holds none. In real use, text and addresses sit where you put them (here a global store, an EU bucket). [GDPR Article 32](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng) requires security suited to the risk.
