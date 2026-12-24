# Sales Call CRM Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sales-call-crm-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

An AI agent can update the CRM after a sales call. One wrong close date and the sales team stops trusting it. This app
decides, change by change, what the agent may save alone and what waits for a person, and it finishes a half-done save
without saving anything twice.

**Live demo: [sales-call-crm-agent-demo.tanglement.dev](https://sales-call-crm-agent-demo.tanglement.dev)**

All companies, people, calls and numbers are invented.

![A sales call beside the changes the agent proposes, sorted into saved alone and waiting for a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sales-call-crm-agent/docs/screenshot.png)

## Try it

1. Open **Call to CRM**. The sample call gives six changes: two the agent may save alone, four that wait for you. The close date waits because the customer said "if". Press the button **Use** February 12, 2027.
2. Tick **Lose the CRM's answer once** and press **Save to CRM**. The follow-up task gets no answer, so the agent stops. The task may or may not be in the CRM.
3. Press **Finish the save**. The CRM had the task from the first try. It is still there once.
4. Open **Past calls test**. The competitor was right in only 6 of 9 clear cases. Move **Right in at least** from 90% to 65%. Back on the call, the competitor may now be saved alone.
5. Press **Use your own call**, change the words, and press **Read this call**.

## Screens

| Screen | What it does |
|---|---|
| Call to CRM | The call, the proposed changes with quote and reason, and the CRM record |
| Past calls test | How often each reader was right on 16 past calls, and the rule for saving alone |
| Log | Who changed what, when, and from which call |

## How the AI is kept honest

- **The model proposes, code decides.** Code looks for the quote in the call, reads the date or amount in it again, and refuses the change if they differ. It knows common English wordings, so an unusual condition can still slip through. The past calls show how often.
- **Unclear words wait for a person.** Conditions, negations, two different dates, or our own side speaking for the customer all hold a change back. The whole line is read, so a quote that leaves out the "if" is still held.
- **The right to save alone is earned.** Close dates, competitors and tasks need 90% right in at least 8 clear past cases. An untested model has earned nothing. Your decisions on clear changes count as new cases, and an undo counts as a wrong one.
- **A lost answer does not become a double.** The agent notes the save before it calls the CRM, then repeats it with the same key. This needs a CRM that accepts such a key, as the small one here does.
- **It still works without a model.** Plain rules read the call instead, and the screen says so.

![The agent stopped after the CRM gave no answer, with one task stuck and the rest waiting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sales-call-crm-agent/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI agent]
  A -->|masked call| M[Language model or plain rules]
  M -->|proposed changes| C[Checks and earned rights]
  P[16 past calls with known answers] --> C
  C --> J[(Agent journal, SQLite)]
  J -->|HTTP, key and version| R[Small CRM, own SQLite]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React, Vite |
| Agent and CRM | Python, FastAPI, httpx between the two |
| Data | SQLite, one file for the agent and one for the CRM |
| AI | An OpenAI-compatible chat address in `LLM_GATEWAY_URL`, plain rules without it |
| Tests | pytest over real HTTP with real time-outs, Vitest for the page logic |

## Run it

Needs Docker, or Python 3.11 and Node for the tests.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/sales-call-crm-agent
docker build -t sales-call-crm-agent .
docker run -p 8080:8080 sales-call-crm-agent
```

Then open port 8080. For the tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** each browser gets its own workspace by a random id. A call you paste stays in it until **Reset sample data**, or until 200 newer workspaces push it out. The model is sent only the call, with e-mail addresses and phone numbers masked. Names are not masked.
- **Edits at the same time:** each CRM field has a version. If the sales rep changes a field after the agent read it, the agent does not overwrite it and asks.
- **What the agent can never do:** close a deal, or allow e-mail again. The CRM also refuses a closed stage from the agent's token.
- **Small sample:** 16 past calls are few. The test shows the worst case beside each share, by the Wilson interval. A real rollout needs many more labelled calls.
- **Model settings:** `LLM_MODEL` and `LLM_API_KEY` are optional. `MODEL_CALLS_PER_HOUR` limits the calls, 200 by default.
- **Data:** kept in `TMPDIR`. A new container starts with the sample data.
- **Not included:** sign-in, a connection to a real CRM, call recording, languages other than English.
