# Which question helper should finance build first?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contract-and-bill-helper-picker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A firm pays for cloud by contract and wants to ask about it in plain words. This app answers a question three ways, marks and prices each, and says which to build first.

**Live demo: [contract-and-bill-helper-picker.demo.tanglement.ai](https://contract-and-bill-helper-picker.demo.tanglement.ai)**

The firm, its papers, its bills and all figures are made up.

![Three answers to one question, each with its source, mark and price](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-and-bill-helper-picker/docs/screenshot.png)

## Try it

1. Press **Answer it three ways**. Way 3 finds that 305.84 US dollars of database discount are owed. The other two do not.
2. Open **How each way came to its answer**. See the old and new discount sentences, each way's passages and the query.
3. Set **Who will ask?** to the contracts team: the advice becomes way 1. For the finance team it is way 3.
4. Open **What it would be on Azure**. Press **Reset sample data** to start over.

## What it does

| Part | What it does |
|---|---|
| Way 1 | Finds the five best passages by shared words, in the contract and the invoice pages |
| Way 2 | Adds a second search by meaning and joins the two rankings |
| Way 3 | Searches the contract like way 2, and asks the bill table with a database query |
| Marks | Right, wrong, or says it cannot tell, against answers written before the run |
| Advice | The cheapest way that gets at least 14 of 16 right and has no wrong answer stating money |

The run behind this repository, 16 questions in each group:

| Who asks | Way 1 right | Way 2 right | Way 3 right | Advice |
|---|---|---|---|---|
| Contracts team | 16 | 16 | 16 | Way 1 |
| Finance team | 9 | 9 | 14 | Way 3 |
| Both | 7 | 4 | 13 | None yet |

## How the AI is kept honest

- **The right answers came first.** A script adds up the amounts from the generated rows, not with the app's query. Code marks each answer. No model grades.
- **Every number must be traceable.** It stands in a passage or row, or comes from a listed sum that code does again. Otherwise the answer is struck out.
- **The model's query is not trusted.** It runs read-only. SQLite's authorizer allows one table and named functions, with row and time limits.
- **Answers are recorded and tied to their prompt.** Each was made from its prompt alone. If a search change alters a prompt, a test fails.
- **Papers are data.** The price sheet holds a sentence that tries to give orders. No recorded answer follows it.

![Why each way got its answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-and-bill-helper-picker/docs/detail.png)

## Who runs it this way

The design follows public documents, each opened on 1 January 2027:

- [Word and vector search joined by rank fusion](https://learn.microsoft.com/en-us/azure/search/hybrid-search-ranking) and [BM25 defaults k1 1.2, b 0.75](https://learn.microsoft.com/en-us/azure/search/index-ranking-similarity).
- [A second ranking of the top 50 results, billed by use](https://learn.microsoft.com/en-us/azure/search/semantic-search-overview), left out here.
- [Test questions, including ones the documents do not answer](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-preparation-phase).
- [A data agent runs read-only queries and does not read PDF or Word files](https://learn.microsoft.com/en-us/fabric/data-science/concept-data-agent), so way 3 keeps a search.
- [Cost export in FOCUS columns](https://learn.microsoft.com/en-us/azure/cost-management-billing/dataset-schema/cost-usage-details-focus).
- [A paused serverless database bills storage only](https://learn.microsoft.com/en-us/azure/azure-sql/database/serverless-tier-overview); [its smallest memory is 2.02 GB](https://learn.microsoft.com/en-us/azure/azure-sql/database/resource-limits-vcore-single-databases).
- [SQLite's authorizer for untrusted statements](https://www.sqlite.org/c3ref/set_authorizer.html).
- [The embedding model that would replace the local vectors](https://huggingface.co/BAAI/bge-small-en-v1.5) (MIT), not used here.
- [List prices](https://prices.azure.com/api/retail/prices).

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> S[Word and vector search] --> P[(Papers and invoice pages)]
  A --> Q[Fenced query] --> D[(SQLite bill)]
  A --> R[(Recorded answers)]
  A --> C[Number check, marks, price, rule]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML page, plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite from the standard library |
| Search | Own BM25 and rank fusion; latent semantic vectors made beforehand with scikit-learn |
| AI | Recorded answers of a Claude model; none is called while the app runs |

## Run it

Needs Python 3.11.

```bash
cd projects/contract-and-bill-helper-picker
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn helperpick.app:app --port 8080
```

## Technical details

- **Privacy:** visitors choose from menus. Nothing they do is stored.
- **Vectors:** counted from these papers, weaker than a trained model. This likely holds way 2 back.
- **Limits:** 48 questions, one run. Wording is marked by pattern, so an unusual phrasing can be marked wrong.
- **One known strict mark:** way 3 states the right July overcharge, but is struck out for writing 8 percent where its rows hold 0.08.
- **After the first run:** no question, answer or rule logic changed. Only the wording of the rule and result sentences changed.
- **Prices:** computed, not measured, from list prices for East US 2 read on 1 January 2027. Tokens are estimated at four characters each.
- **Model:** prices stand for GPT-5.4 mini, answers come from a Claude model. Run the counts again with the chosen model.
- **Assumptions:** the database is awake 176 hours a month. It is billed at 0.673 vCores, its memory floor, though its smallest size is 0.5.
- **Main choice:** a model writes the query inside a fence. Fixed reports were not taken, as they answer only planned questions.
- **At ten times the size:** search would move to a search service and every answer would be recorded again.
- **Left out:** typed questions, uploads, a dashboard and a fourth way. The SQL was run on SQLite only.
- **Real data:** contracts and bills would stay in the firm's chosen region, under its confidentiality clauses and privacy law. This demo holds none.
