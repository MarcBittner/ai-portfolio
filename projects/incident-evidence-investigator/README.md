# Incident Evidence Investigator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://incident-evidence-investigator-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

After a near miss, a safety investigator has to read statements, logs, permits and old reports,
then work out which protections failed. This app does a first pass: it gathers records, builds a
timeline, lists causes with their records and suggests fixes. The investigator accepts or rejects.

**Live demo: [incident-evidence-investigator-demo.tanglement.dev](https://incident-evidence-investigator-demo.tanglement.dev)**

The incidents, sites and people are invented. Two records summarise real safety rules.

![Causal threads for an arc flash near miss](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-evidence-investigator/docs/main.webp)

## Try it

1. The page opens on **INC-214**, an arc flash near miss. Under **Causal threads and corrective actions** are four cards. One is marked **happened before**: last year's fix for the same failure was a reminder email.
2. Click the record id E-04 on that card. Its row is highlighted under **Evidence used in this run**.
3. Set **Retrieval** to **keyword** and press **Run investigation**. The mark disappears, because word search does not find the old report. Set it back to **hybrid+graph** and run again.
4. Press **Accept** or **Reject** on each card, then **Submit review**. The report gives causes and actions for the accepted cards and lists the rest as open questions.
5. Press **Run regression set** to compare the four retrieval modes on the three incidents.

## What it does

| Part | What it does |
|---|---|
| Causal threads and corrective actions | One card per failed protection, with its records, a status and a proposed fix |
| Timeline | The retrieved records that have a time, sorted by time of day |
| Evidence used in this run | The records retrieved and how each was found |
| Trace | Pipeline steps and their timings. It leaves out the review step, and lists a graph query even in modes that make none |
| Evaluation | Runs the labelled incidents and sample statements for the quality gate |

## How the AI is kept honest

- **The causes come from tagged records, not from a model.** Records carry hand-made tags for the protections they show as failed or held. A model can only reword a card's statement. Reading those tags out of raw documents is not included.
- **A model draft is checked before it replaces the plain statement.** It must cite records retrieved for that card and avoid a list of blame words, and its figures are compared with the cited records. Limit: the check skips text written like a record id, such as T-45, a figure written in words passes, and truth is not tested.
- **In INC-214, the graph brings in an old report that word search misses.** It follows hand-made links from the equipment to its procedure and the reports about the same protections. In the other two incidents, keyword search finds the earlier report too.
- **The report waits for a person.** The server refuses a review unless each card is accepted or rejected. There is no sign-in, so anyone who can open the page can review.

![The report after a review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-evidence-investigator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  R[Retrieve] --> S[Timeline, controls, history]
  S --> C[Causal analysis]
  C -->|a cause seen in one kind of record, once| X[Search again]
  X --> S
  C --> D[Draft statements]
  D --> G[Quality gate]
  G --> H[Investigator review]
  H --> P[Report]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Pipeline | LangGraph `StateGraph` with an `interrupt` for review |
| Graph store | Kuzu, embedded, queried with Cypher, built in memory at start |
| Search | BM25, TF-IDF cosine and rank fusion, written in the project; no embedding model |
| AI | Optional gateway named in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn iei.api:app --port 8080
```

Then open port 8080 on your machine in a browser.

## Technical details

- **Model:** with `LLM_GATEWAY_URL` set, **Draft statements with AI** can be ticked; each card is one call. The app sends no API key and no model name. A rejected draft, or a call answered with HTTP 500, leaves the plain statement. Some broken replies, such as an empty list of choices or a response shorter than its declared length, fail the whole run.
- **Privacy:** the gateway receives the text of the invented records, and the visitor's forwarded address in an `x-visitor-id` header.
- **Data:** three incidents. The expected records and causes were written by the author, so the regression set catches breakage and does not measure accuracy on real incidents.
- **State:** the newest 60 runs are held in memory and lost on restart.
- **Tests:** the graph queries, the review pause and report, gate cases, model outage and rejection, search scoped to one case, and the labelled retrieval set.
- **Not included:** uploading your own records or a login.
