# Scorecard for a document agent pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://document-agent-platform-scorecard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

AI agents read contracts, invoices and purchase orders and record what they find. This page
shows whether that work is on time, correct and affordable. When it is not, it names a likely
cause and proposes a change for a person to approve.

**Live demo: [document-agent-platform-scorecard.demo.tanglement.ai](https://document-agent-platform-scorecard.demo.tanglement.ai)**

All data is invented: documents, prices and every infrastructure change are simulated.

![The scorecard with a breached cost objective and its diagnosis](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/document-agent-platform-scorecard/docs/main.webp)

## Try it

1. The page opens on "The bill jumps, nothing errors". Runs finish without error, but the cost objective is burning.
2. Press **Diagnose**. The cause is a prompt release, with its evidence listed.
3. Press **Approve and apply** with the name empty. It is refused. Type a name, press it again, and compare the two columns.
4. Pick "Savings numbers look too good" and press **Diagnose**. Redelivered messages were written again, so reported savings are too high.
5. Press **Run the eval** at the bottom of the page.

## What it does

| Part of the page | What it shows |
|---|---|
| Pick an hour | Four simulated hours, four objectives and two charts |
| What is wrong, and what should change? | The cause, the evidence, an incident note and any proposed change |
| Follow one document through the agent | The steps of a sample run and their times |
| Does the diagnosis hold up? | The rules scored on 60 seeded hours |

## How the AI is kept honest

- **Code decides the cause.** Fixed rules read the hour and pick the cause, the evidence and the change. They are tested against this simulator, not against real incidents.
- **A model's note is checked.** It is rejected if it cites no existing evidence id. The words are not checked, so a correct number used wrongly passes.
- **A change needs a name.** Where a change is proposed, the server refuses an empty name. There is no sign-in, so a short made-up name works.
- **Correct data is an objective.** A duplicate write raises no error, so the page counts repeated writes. It counts duplicates from redelivery in the simulator.
- **Cost is an objective.** A release can raise cost while runs succeed, so the page shows the share of runs under $0.030. The prices are illustrative.

![The before and after table of an approved change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/document-agent-platform-scorecard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[Simulated hour]
  A --> C[Objectives and diagnosis rules]
  C --> S
  A --> N[Incident note and its check]
  N -.->|optional| M[Chat completions endpoint]
  A --> P[Approval and audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file with inline script |
| Data | Seeded simulation in code, no database |
| AI | Optional chat completions endpoint for the note |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/document-agent-platform-scorecard
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m docplatform.evaluate
uvicorn docplatform.api:app --port 8080
```

Then open http://localhost:8080 in a browser. To have a model word the note, set `LLM_GATEWAY_URL` before starting the server, to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name, and tick "let a model word the incident note".

## Technical details

- **What applying means:** the server simulates the hour again with the change and shows both. When workers are added, some documents differ between the two. The duplicate fix also cleans earlier rows. Nothing real is changed.
- **Traces:** after the queue wait, step times are a simulated run time split by fixed shares. They are shaped like OpenTelemetry spans and are not exported.
- **Eval:** it passes if each class is diagnosed in at least 14 of 15 hours and each change lowers the burn it targets.
- **Metrics:** `GET /metrics` returns burn rates and cost per document as text.
- **Privacy:** when the model box is ticked, a configured endpoint gets a fixed instruction, the cause, the evidence lines, the proposed change and, if the request has one, a forwarded visitor address.
- **State:** the audit list keeps up to 50 entries in memory and is lost on restart.
