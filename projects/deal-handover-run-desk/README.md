# Deal handover: from signed papers to four systems

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deal-handover-run-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

When sales closes a deal, somebody copies facts from papers into the CRM, the onboarding tool and billing. Papers
disagree, and an automation that fails halfway leaves double records. Here an agent reads the papers, asks a person about
what is unclear, and writes to each system once.

**Live demo: [deal-handover-run-desk-demo.tanglement.dev](https://deal-handover-run-desk-demo.tanglement.dev)**

The customer and papers are invented. The four systems are simulated inside the app.

![Two decisions the agent needs before it may write, next to the marked papers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deal-handover-run-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says "2 decisions before the agent may write". The order form says 120 seats, the customer's email says 150.
2. Press **Use** 150. A new question appears, because the signed price is for 120 seats. Press **Bill the signed** 120 seats. Then press **Keep this promise**.
3. Read the values of the four writes, type a name in **Your name** and press **Approve the four writes**.
4. Under **What should go wrong?** leave the first fault and press **Run the four writes**. The onboarding tool saves the project and then goes silent. The page says "Stopped halfway: one write is uncertain".
5. Press **Check and continue**. The agent asks the tool for the key of that write, finds the project and does not send it again. The page compares this with a script that just sends again: 2 projects.

## What it does

| Part | What it does |
|---|---|
| The papers | Marks the words each fact came from. You can paste your own papers |
| Decide | Asks about facts that disagree, missing facts, unsigned promises and seats without a price |
| What the agent understood | Lists each fact with its paper. A person can change it, or take an answer back, before the run |
| The four writes | Shows the exact values, takes the approval, runs and recovers |
| What is in each system now | Counts the records, so that a double one would show |
| Log of this handover | Who decided and approved, and what each system answered |

## How the AI is kept honest

- **A fact needs its words.** A model may propose facts, but code keeps one only if the quote is in the paper and contains the value. The limit: a real quote can land under the wrong field, and a model can miss a promise. A person sees the marked papers next to the facts.
- **The model does not write to systems.** Code builds the four writes from settled facts, so an instruction hidden in a paper cannot add a write. The limit: the text of a promise goes into the project and the draft email once a person keeps it.
- **An approval holds for exact values.** It is tied to a fingerprint of the four writes. Changing an answer ends it. The limit: there is no sign-in, and the handover is kept in the browser, where it could be altered.
- **Silence is not failure.** Each write has a key and is noted as sent before the call. After a timeout or a crash the agent looks up the key first. The limit: the faults are simulated here. Real use needs that note in a database and systems that can find a record by its key.
- **The page says who read the papers.** The sample opens with built-in word rules, so that it looks the same each time. With a model connected, **Let the language model read them** asks it. If that fails, the rules stay. The limit: word rules know common labels and phrases, not free text.

![The run after recovery: one project, found under its key and not sent again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deal-handover-run-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the handover] --> A[FastAPI]
  A --> E[engine.py: decide, approve, write, recover]
  E --> F[facts.py: read and check facts]
  F -. optional .-> M[Model gateway]
  E --> S[Four simulated systems]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| AI | Optional gateway, `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/deal-handover-run-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
uvicorn handover.main:app --port 8080
```

Then open http://localhost:8080. For a model, first set `LLM_GATEWAY_URL` to an OpenAI-style gateway that
needs no key and picks the model itself. Tested with a stand-in gateway, not a real model.

## Technical details

- **Privacy:** the handover lives in your browser. The server keeps no copy. Before papers go to a model, email addresses and most phone numbers are hidden, and the page shows the text that was sent. Names stay.
- **Faults to try:** a timeout after saving, a timeout before saving, a crash after billing, and a colleague who edits the deal first.
- **Limits:** 6 papers of 12,000 characters, amounts in US dollars, full dates with a year, English papers.
- **Not included:** sign-in, real connectors, sending the email and alerts.
