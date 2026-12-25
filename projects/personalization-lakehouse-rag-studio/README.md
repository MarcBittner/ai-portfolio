# Personalization on a lakehouse

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://personalization-lakehouse-rag-studio.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A site that offers people roles, sessions, mentors and projects has to choose what to
show each person. This app builds that choice from member activity, says why each item
was picked, and answers questions about the data.

**Live demo: [personalization-lakehouse-rag-studio.demo.tanglement.ai](https://personalization-lakehouse-rag-studio.demo.tanglement.ai)**

All members, opportunities and events are synthetic.

![Recommendations for a member, each with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/personalization-lakehouse-rag-studio/docs/main.webp)

## Try it

1. Press **Ingest batch 1**, then **Add batch 2 (incremental)**. The table shows rows received, quarantined with the failed rule, merged as repeats and added.
2. Keep member U001 and press **Hybrid**, then **Popularity only**. Each item carries a reason. Choose U041, a new member, press **Hybrid**, and the list falls back to popularity.
3. Press **Run offline evaluation**. It compares both rankings on members whose last event is something new to them.
4. Under Ask the lakehouse, press **Which opportunities are most popular?** to see its SQL and result. Press **Something unrelated** to see a refusal.
5. Press **Search** for the passage about a new member, then **Ask** to see which tool the agent chose.

## What it does

| Part | What it does |
|---|---|
| Build the lakehouse | Loads event batches and reports what was kept and why not |
| Recommendations with reasons | Ranks opportunities for a member |
| Ask the lakehouse | Runs one of four reviewed SQL questions |
| Vector search over the playbook | Finds the closest passages of design advice |
| Ask the agent | Picks a tool and words the answer |

## How the AI is kept honest

- **Gold tables are built with SQL over validated events.** A row with a missing member, unknown member, unknown opportunity or unknown action word goes to quarantine. The limit: the page's recommendations always use both batches, whatever you ingested.
- **Each recommended item carries a reason.** The reason names a similar item, shared tags or popularity. The limit: when neither signal is strong, the reason is only popularity.
- **Your words never become SQL.** A question picks one of four fixed statements. The limit: matching is by keyword.
- **A model only words the answer.** Its text is shown when it shares at least three longer words with the retrieved facts. The limit: a wrong answer using those words passes.
- **The ranking is tested against popularity.** A test fails unless the hybrid hit rate is higher. The limit: the sample is small and synthetic.

![The offline evaluation comparing hybrid ranking with popularity](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/personalization-lakehouse-rag-studio/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Event batches] --> B[Bronze] --> V{Rules}
  V -- fail --> Q[Quarantine]
  V -- pass --> S[Silver] --> G[Gold tables]
  G --> R[Recommender]
  A[Question] --> T{Router}
  T --> R
  T --> L[Reviewed SQL]
  T --> P[Passage search]
  R & L & P --> W[Model wording or plain extract]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI and Uvicorn |
| Data | SQLite in memory, built from a seeded generator |
| Vectors | Hashed words and word pairs, exact scan |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn plakehouse.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to enable model wording.

## Technical details

- **Data.** 40 members and 32 opportunities. Event weights are view 1, save 2 and apply 3.
- **Ranking.** Half co-occurrence among similar members, 0.35 tag match and 0.15 popularity. A member with no events gets popularity alone.
- **Search.** The vectors are lexical, not a neural embedding. There are 12 passages.
- **Playbook.** Its passages are design advice. Access filtering, answer caching and streaming ingestion that they describe are not built here.
- **Tests.** They cover quarantine and merging, gold tables, the recommender, search and the agent routes.
- **Limits.** No sign-in: the page lets you pick a member. State is rebuilt in memory on restart.
- **Privacy.** Only Ask the agent calls the gateway.
