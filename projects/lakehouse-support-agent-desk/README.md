# Support-desk agent on a lakehouse

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lakehouse-support-agent-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A support team lets an agent close tickets, and needs to notice when it starts closing
them wrongly. This demo loads and cleans the data, measures the agent week by week,
raises alerts and shows whether a fix made things better.

**Live demo: [lakehouse-support-agent-desk-demo.tanglement.ai](https://lakehouse-support-agent-desk-demo.tanglement.ai)**

All companies, tickets and invoices are invented.

![Weekly accuracy with alerts from the agent evaluation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lakehouse-support-agent-desk/docs/main.webp)

## Try it

1. Press **Ingest batch 1**, then **Ingest batch 2 (incremental)**. The tables show row counts and how many rows failed each rule.
2. Press **Which plan has the most overdue invoices?** to see the query and its result. Type "What is the weather?" and press **Ask**: no query covers it.
3. Press **Run the evaluation**. Weeks 1 to 4 stay above the 85% floor. In weeks 5 and 6, partner payout tickets arrive, some are closed with the wrong answer and alerts appear.
4. Press **Add payout rule and re-run**. The release gate reports PASS. The drift alerts stay, because the words are still new.
5. Press **Draft handoff note (model)**. The page shows the facts sent, the answer if one is kept, and the model tier.

## What it does

| Part | What it does |
|---|---|
| Build the data foundation | Loads three sources, sets bad rows aside and builds summary tables |
| Ask the gold views | Answers three prepared questions with their SQL |
| Measure the agent | Accuracy, wrong answers, unseen words, latency and estimated cost by week |
| Fix it behind a gate | Re-scores the same tickets with a payout rule and compares |
| Draft handoff note | A model writes a short note from the evaluation facts |

## How the AI is kept honest

- **The agent being measured is rules, not a model.** A language model writes the handoff note; the figures and the gate come from code. The limit: the note is kept if it shares a few words with the facts, so it can still misstate them.
- **Questions run prepared SQL.** A typed question is matched to one of three reviewed queries or refused. The limit: the match counts keywords, so a different question using two keywords of one query gets its answer.
- **A wrong close is counted apart from an escalation.** The table lists wrong answers per week. The limit: escalating a kind of ticket the rules do not cover counts as correct.
- **New words raise an alert without labelled answers.** An alert fires when over 12% of a week's tickets use a word unseen in weeks 1 and 2. The limit: it flags new wording, not wrong answers.

![The release gate after adding the payout rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lakehouse-support-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One web page] --> A[FastAPI app]
  A --> L[(SQLite: bronze, silver, gold, quarantine)]
  L --> Q[Prepared queries]
  L --> R[Rule agent] --> E[Evaluation and gate]
  E --> M[Model gateway, optional] --> N[Handoff note]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory, with attached databases as schemas |
| Page | One static HTML file with plain browser script |
| AI | Optional model behind a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn lakehouse_agent.api:app --port 8080
```

## Technical details

- **Data:** 241 tickets over six weeks, 90 invoices and 30 companies in the first batch. Tickets for an unknown account are set aside.
- **Alerts:** weekly accuracy under 85%, wrong closes over 3% of tickets, or unseen words over 12%.
- **Gate:** it passes when no week got less accurate and there are fewer alerts. It reports a verdict and changes nothing.
- **Run records:** an agent run returns an id, version, input hash, tools, decision, owner, latency and estimated cost. They are not stored. The page lists the first six that were wrong or missed.
- **Known fault:** the risky accounts query counts each overdue invoice once per ticket, so its amounts are too high.
- **Cost:** token counts are estimated from text length at an illustrative price.
- **Model:** set `LLM_GATEWAY_URL` for the note. Without it there is no model text. An odd gateway reply can end in a server error.
