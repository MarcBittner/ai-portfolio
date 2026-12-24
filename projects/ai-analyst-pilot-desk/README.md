# An AI data analyst pilot, from first call to yes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-analyst-pilot-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A company trying an AI analyst needs its wishes written down, its questions answered with
agreed definitions, and a clear list of what is still open. This app does those three things
for one pilot.

**Live demo: [ai-analyst-pilot-desk.demo.tanglement.ai](https://ai-analyst-pilot-desk.demo.tanglement.ai)**

The partner company and its data are invented.

![A question answered with its plan and SQL](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-analyst-pilot-desk/docs/main.webp)

## Try it

1. Press **Extract requirements**. The call notes become a table of needs, each quoting the partner.
2. Press **Revenue by region in Q3**. You see the answer, the plan and the SQL.
3. Press **What was gross margin by category?**. It declines, because no cost data is synced. Press **Add to partner's open list**.
4. Press **Compare: free-form text-to-SQL** to see a query written without the agreed definitions.
5. Press **Record decision** on each blocking item until the gate reads technical yes, then press **Show integration spec**.

## What it does

| Part | What it does |
|---|---|
| Discovery notes to requirements | Labels the needs it picks up by kind and says whether the product covers them |
| Ask the analyst | Answers from a fixed set of metrics and declines some questions |
| Open list and technical yes | Open questions and gaps, with a gate and a spec |
| Is it dependable? | Scores on labelled questions, with and without a model |

## How the AI is kept honest

- **The model picks, code writes the query.** The model suggests a metric and a grouping, code checks them, and code builds the SQL and the answer sentence. A decline can show the model's own words. Limit: the rules can override the model, and a wrong grouping inside the list is possible.
- **Filters come from your words.** Regions, periods and other filters are read from the question, not from the model. Limit: only listed values and Q1 to Q3 are understood, one of each kind, and other periods are ignored.
- **Some questions are refused before the model.** Under **Ask**, words such as delete or email, and topics such as margin, stop the question in code. Limit: it is a word list, so other phrasing is not caught by it.
- **Free-form SQL runs on a short leash.** It may only read and is stopped after a set number of database steps. Limit: it can still give a wrong number.
- **A quote is cut from the notes.** The model returns sentence numbers, not text. Limit: notes are split at full stops, so an abbreviation cuts a quote short, and a label can be wrong.

![The open list and the gate before decisions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-analyst-pilot-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  N[Call notes] --> E[Model or rules] --> R[Requirements] --> O[Open list and gate]
  Q[Question] --> P[Code refusals]
  P --> M[Model or rules pick a plan]
  M --> S[SQL built from the semantic layer]
  S --> D[(SQLite)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic |
| Data | SQLite in memory with seeded orders |
| Definitions | A small semantic layer in Python, exported as YAML |
| Model | Optional, behind `LLM_GATEWAY_URL`, with rules without one |
| Page | One static HTML file |
| Tests | pytest, plus a gate on labelled questions |

## Run it

Needs Python 3.11 or newer. The app is at http://127.0.0.1:8080. The `evaluate.py` step checks the labelled questions.

```bash
cd projects/ai-analyst-pilot-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m pilot_desk.evaluate
uvicorn pilot_desk.api:app --port 8080
```

## Technical details

- **Data:** 3,000 orders and 120 customers generated from a fixed seed, so each start has the same rows.
- **Unnamed metric:** when the question names none, the model's reading is shown as needing confirmation.
- **Fallback:** a model plan that fails the checks is not used. The rules answer if they can, and the page says so.
- **Gate:** technical yes needs requirements, some decision text on each blocking item and a passing eval. The **Record decision** button writes a preset sentence.
- **Eval:** the labelled set is small and written with the rules. The held-out paraphrases fail with rules alone.
- **State:** held in memory for up to 200 visitors and lost on restart.
- **Not included:** a real warehouse, user permissions, Slack and sign-in.
