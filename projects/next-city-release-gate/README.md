# Can the next city go live today, without code?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://next-city-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL with pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
![WordLlama](https://img.shields.io/badge/embeddings-WordLlama-555)
![Claude recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A team sells an assistant that answers questions from each city's zoning code, the rules on what may be built where. Adding a city should mean adding a settings file, and it must not break the cities already live. This app scores every city on test questions and switches the new one on only when all pass.

**Live demo: [next-city-release-gate-demo.tanglement.dev](https://next-city-release-gate-demo.tanglement.dev)**

All cities, rules and test questions are made up.

![The board of cities with Harbor not ready](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/next-city-release-gate/docs/screenshot.png)

## Try it

1. Read the red line under **Score and release Harbor**: 3 of 8 questions miss. Below it, the table of required yards is shown cut into pieces.
2. Press **Change the shared code**. It is refused. Harbor would miss 2 instead of 3, but Brackenford now answers a question about bees that its code never covers.
3. Tick **Keep tables whole**, **"street" also means "front"** and **"cars" also means "parking"**. Press **Score and release Harbor**. Harbor turns live as version 2, and the answer shows 25 feet with the quoted table row.
4. Under **Can one city read another?**, leave **Ask as** on Quillmoor and press **Ask**. Quillmoor's question can read 0 rows of Brackenford.
5. Press **Roll back**. Version 1 serves again and Harbor is off.

## What it does

| Part | What it does |
|---|---|
| Settings file | Text cutting, words that mean the same, search type, reranking |
| Question for Harbor | The first missed question, or once live the answer and its section |
| All cities | Per city: right section found, answer backed by the text, refused when it should |
| Shared code | One change for every city; refused if a live city fails |
| Versions | Shows the serving version and rolls back |
| Cross-city question | Asks as one city about another's district |

## How the AI is kept honest

- **Code refuses before any model is asked.** Unknown districts, blocked topics and unmatched questions are refused by code. The release gate counts that decision.
- **Every worded answer is checked.** Each quoted line must be in the cited section, and so must each number, apart from the lot number the asker typed. A live model reply that fails is dropped. The check does not test meaning.
- **The page says who wrote each answer.** Claude replies were recorded once while building, with their prompts. Other questions get rule answers. A live model at `LLM_GATEWAY_URL` is used only for the cross-city question box.
- **A release builds beside the old index.** Both happen in one transaction. If a city fails, the new rows are rolled back and the version number does not move.
- **One city cannot read another.** The app's database role owns no table and cannot bypass row rules. Each transaction names its city. With none set, it sees no rows.

![The answer with its quoted table row after release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/next-city-release-gate/docs/detail.png)

## Who runs it this way

- The [PostgreSQL manual on row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) states that with no matching policy nothing is visible, and that owners and superusers normally bypass policies. Read from the manual's Debian package.
- [DeepEval](https://pypi.org/project/deepeval/) scores retrieval and faithfulness in build pipelines. This app uses its own checks, not that library.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> G[release.py: build, score, move pointer]
  G --> C[(PostgreSQL: pgvector, full text, row rules)]
  G --> E[WordLlama embeddings]
  G --> R[answer.py: evidence or refusal]
  G --> W[writer.py: recorded, live or rules]
  W --> V[ground.py: check]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Search | pgvector cosine distance, PostgreSQL full text, merged by reciprocal rank |
| Embeddings | WordLlama, 256 dimensions, bundled in its package, runs on CPU |
| Rerank | Word-by-word similarity with the same model |
| Map | PostgreSQL point-in-polygon on a made-up district map |
| Tests | pytest against PostgreSQL with pgvector, ruff |

## Run it

Needs Python 3.11 and PostgreSQL with the pgvector extension. The database user must be able to create an extension and a role. The app drops and recreates its three tables at start, so use an empty database.

```bash
cd projects/next-city-release-gate
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user:password@localhost:5432/citygate
pytest
python -m citygate
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a random cookie keeps each visitor's releases apart; typed questions are not stored.
- **Limits:** questions are capped at 200 characters; only the 60 latest visitor copies are kept.
- **Data:** a city is `city.toml` plus `code.txt`; a test adds a city with those two files only.
- **Tests:** row rules, cutting, refusals, release, roll back and model fallback.
- **Assumption:** 6 to 8 test questions per city stand in for a much larger set.
- **Left out:** PDF upload, sign-in and user screens, because the question here is the release decision.
- **Main choice:** one table with row rules; the option not taken was a separate database per city.
- **At ten times the size:** score in a background job and add a vector index; search is an exact scan today.
- **People's data:** none is collected; a real service would need retention and public records rules for residents' questions.
