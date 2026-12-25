# Knowledge graph access guard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://knowledge-graph-access-guard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company assistant can know more than the person asking is allowed to see, and some of
what it knows is out of date. This app lets a model propose which facts to cite in an
answer, then checks each citation against the asker's role and the age of the fact.

**Live demo: [knowledge-graph-access-guard.demo.tanglement.ai](https://knowledge-graph-access-guard.demo.tanglement.ai)**

The company, people and parts are invented.

![A proposed set of citations with the result of each check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/knowledge-graph-access-guard/docs/main.webp)

## Try it

1. Press **Contractor asks about Helio Dynamics**. The search returns five facts, and four of them are above a contractor's clearance.
2. Press **Ask the model**. A label says who answered. The model gets at most two tries. With no model set up, the rule planner answers.
3. Press **Use the rule planner**, then **Approve**. You see the one fact the contractor may get, and a count of what was held back.
4. Press **Try a risky change by hand**. It cites confidential and export-controlled facts. On this case it is marked BLOCKED, with the failed checks listed.
5. Press **Engineer asks about the bracket**, then **Use the rule planner**. The engineer is allowed an export-controlled fact.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Loads a role and a question, which you can edit, plus an optional list of fact ids |
| What the checks find | Counts the facts and lists the problems found |
| Proposed change | Shows the cited fact ids, the answer mode and the result of each check |
| Approved output | Shows the evidence list and the recent approvals |
| Evaluation | Scores the parts that run without a model against fixed cases |

## Why it is built this way

- **Citations are checked after the model answers.** A cited fact must be one the search returned, within the role's clearance and at most 90 days old. A proposal that breaks this does not pass. The limit: the check covers fact ids, and the app writes no free-text answer.
- **The answer mode has to be honest.** If some returned facts are withheld, the mode must be partial. If none can be used, it must be refuse. The limit: a mode word the app does not know is read as answer and then checked as such.
- **Leaving out a fresh, permitted fact also fails.** A proposal that drops a fresh, permitted fact is blocked, so citing nothing does not pass when there is something to cite. The limit: only facts the word search returned are considered.
- **It runs without a model.** With no gateway set, or one that refuses the connection, a rule planner picks the citations. The limit: some other gateway failures end in a server error.

![A risky change typed by hand, blocked with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/knowledge-graph-access-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One web page] --> A[FastAPI app]
  A --> S[Word search over facts in code]
  S --> P[Proposal]
  M[Model gateway, optional] --> P
  R[Rule planner] --> P
  P --> G[Citation checks]
  G -->|passed| O[Approval and audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with no build step |
| AI | Optional model behind a chat completions endpoint |
| Data | Facts with labels and ages, written in `domain.py` |
| Tests | pytest, plus an evaluation command |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest -q
python -m kgguard.evaluate
uvicorn kgguard.api:app          # http://127.0.0.1:8000
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions server before starting the app. The app adds `/v1/chat/completions`.

## Technical details

- **What the model reads:** it is sent the text of the facts the search returned, or of the ids you typed, including ones the role may not see. The checks filter what it may cite, not what it reads. Do not point it at a model that must not see them.
- **Sign-in:** there is none. The role is chosen on the page, so this shows the checks and does not secure real data.
- **Search:** simple word matching, at most eight facts.
- **Data:** proposals and the audit list live in memory and are lost on restart. All visitors share one audit list.
- **Evaluation:** it scores the analysis, the citation checks and the rule planner. It does not score a live model. It exits with an error if a case fails.
- **Not included:** a real graph store, embeddings and written answers.
