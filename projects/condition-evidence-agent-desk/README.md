# Condition evidence agent desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://condition-evidence-agent-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A doctor has a few minutes before each visit, and a long chart can hide a lasting condition that
nobody added to the problem list. This demo reads the chart first, suggests what is missing, shows
the lines behind each suggestion, and waits for the doctor to accept or reject it.

**Live demo: [condition-evidence-agent-desk.demo.tanglement.ai](https://condition-evidence-agent-desk.demo.tanglement.ai)**

All patients and records are invented. Nothing here is medical advice.

![A suggested kidney condition with the chart lines that support it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/condition-evidence-agent-desk/docs/main.webp)

## Try it

1. Press **Find missing conditions**. For the first patient you see one suggestion, **Chronic kidney disease, stage 3**, with two low lab results and a note line. Open **Looked at and not suggested** to see a sister's diabetes left out.
2. Press **Accept**. A kidney recheck appears under **Follow-up tasks**, and the condition joins the problem list on the patient's card.
3. Click the second patient card and press **Find missing conditions**. Type a reason in **Reason for rejecting** and press **Reject**.
4. Press **Run the release check**. It now says **Blocked**, with one wrong: your rejection became a test label, and the rules still suggest that condition.
5. Click the fourth patient card and press **Run a careless agent**. Five of its thirty calls are refused, each with the reason.

## What it does

| Part of the page | What it does |
|---|---|
| Today's visits | The patients of the chosen practice, with their problem lists |
| Find missing conditions | Runs the review and shows suggestions with their evidence |
| Tool calls | Each step of the run, its arguments, and whether it was refused |
| What the planner could see | The chart lines that were read, minus the details listed under Privacy |
| Release check | Compares the fixed rules with the labelled answers, including your decisions |
| Audit log | The latest runs, decisions and refusals |

## How the AI is kept honest

- **By default no model runs.** Fixed rules choose the steps. **Let a live model choose the calls** needs a gateway. If the gateway fails or the model's text is not a tool call, the rules start over, with a note. A reply with `null` text or no choices gives an error.
- **A run is bound to one patient.** Both the patient and the practice are fixed before the first call, so a call that names another patient is refused. The **Signed in as** menu is only a stand-in: there is no real sign-in.
- **A suggestion needs lines the run has read, and they must meet a rule.** Kidney disease needs two low results at least 90 days apart. The rule does not grade severity: it says "stage 3" for lower values too.
- **Relatives and denials are filtered by a word list.** "Sister", "denies" and "rule out" are on it. "Aunt with heart failure" and "heart failure unlikely" are not caught, so a doctor still has to read the line.
- **The agent has no tool that changes the chart.** A physician's **Accept** adds the condition. The release check tests the fixed rules on five patients, not a live model.

![A careless agent whose calls are refused with reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/condition-evidence-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[FastAPI: api.py]
  A --> P{Planner in agent.py}
  P --> R[Fixed rules]
  P --> C[Scripted mistakes]
  P -.optional.-> M[Model gateway]
  R --> K[Checks on each call]
  C --> K
  M --> K
  K --> S[(SQLite: notes, labs, drugs)]
  K --> Q[Suggestion waits for a physician]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Search | SQLite full-text search (`fts5`), ranked with `bm25` |
| Page | React 18 and TypeScript, built with Vite |
| AI | Optional model behind a gateway, called at `/v1/chat/completions` |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 22. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm test && npm run build && cd ..
pytest -q
python -m conddesk
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before the last command to try a model.

## Technical details

- **Privacy:** the current patient's name, birth date, record number and phone number are removed from chart lines before a planner sees them. Names of relatives or staff in a note would stay.
- **Limits:** a run stops after 30 calls and reads at most 4000 characters of chart text. No new model call starts after 45 seconds.
- **Model gateway:** the request carries no key and no model name, so the gateway must supply both.
- **State:** reviews are kept in memory per visitor, for up to 200 visitors, and are lost on restart.
- **Data:** 14 documents and nine lab rows from two practices. One repeated lab row is dropped on loading.
- **Roles:** a coordinator can run the review but not decide. The billing role gets the problem list only.
- **Tests:** they cover loading, search limits, the evidence rules, refusals, decisions and the release check.
- **Not included:** real sign-in, a connection to a health record system, and conditions beyond the six in the code.
