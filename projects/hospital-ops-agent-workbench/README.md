# Hospital Operations Assistant Workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hospital-ops-agent-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A patient can be ready to leave a hospital and still wait, because nobody booked the ride or
the insurer has not answered. This app shows an assistant that walks a written procedure for such
requests, and hands over to a person when a step fails.

**Live demo: [hospital-ops-agent-workbench.demo.tanglement.ai](https://hospital-ops-agent-workbench.demo.tanglement.ai)**

All patients, beds, clinics and requests are invented. It is not medical software.

![A resolved request with each step the assistant took](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-ops-agent-workbench/docs/main.webp)

## Try it

1. Under **1. Try a request**, press **C1**. The patient is cleared and approved, so the assistant holds a bed, requests a wheelchair van and ends with "resolved".
2. Press **C5**. The insurer has said no, so the assistant stops at that step and the outcome is "escalated".
3. Press **C10**, a question about the cafeteria. No procedure fits, so the outcome is "fallback".
4. Press **Run regression**. It compares the first and the tuned set of rules on 12 labelled requests. The first gets 83% right, the tuned one 100%.
5. Press **Refresh** under the monitoring heading. The cafeteria question is now in the list of requests that could not be placed.

## What it does

| Part | What it does |
|---|---|
| Try a request | Takes a written request, picks a procedure and shows each step with its result |
| A/B regression | Scores two versions of the rules, and lists what the new one fixed or broke |
| Monitoring | Counts recent outcomes and lists the requests that matched no procedure |
| Conversation logic | Writes out the procedures as a document, from the same data the app runs |

## How the AI is kept honest

- **The model does not choose the steps.** Keywords pick one of three procedures, and code walks it. The model gets the finished steps and writes one summary sentence. The limit is the keywords: the word "send" alone is enough to start a referral.
- **Some made-up numbers are dropped.** The code's own wording is shown instead, and the page says so. The check covers digits only, and looks for them anywhere inside the facts, so "10" passes because the facts hold "P-101". A wrong statement without one, such as a refusal that did not happen, gets through, and so does a number in words.
- **A failed step goes to a person.** The run ends as "escalated" at the first failure and does not book what comes after. The limit is that this is a label on the page: the app does not send a message to anyone.
- **Two versions of the rules are scored side by side.** The regression lists what the tuned version fixed and what it broke. The rules were tuned on the same 12 requests, so 100% here says little about new wording.
- **The app works without a model.** The steps and outcomes are the same, and only the summary changes to the code's own wording, which is longer and less smooth.

![The regression of the two versions of the rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-ops-agent-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[Keyword match]
  K --> E[Procedure engine]
  E --> T[Simulated hospital tools]
  E --> S[Finished steps]
  S -->|optional| M[Model gateway]
  M --> C[Number check]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | Invented patients and beds in Python, no database |
| AI | A language model behind the address in `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
pip install -e ".[dev]"
export LLM_GATEWAY_URL=...   # optional, address of a model gateway
uvicorn opsbench.api:app --port 8080
```

Leave the export line out to run without a model. Open port 8080 on your machine. Run the tests with `pytest -q`.

## Technical details

- **Procedures as data:** `src/opsbench/engine.py` holds the three procedures: leaving hospital, a referral and an open slot in the schedule. A check at `/health` reports steps that point to a missing tool or step. It reports them and does not block a run.
- **Step limit:** a run stops after 12 steps and goes to a person.
- **Simulated tools:** they read invented data and change nothing. The number of open beds stays the same after a booking.
- **Privacy:** there is no login. The monitoring list is shared by visitors and shows the text of requests that matched no procedure, so do not type real patient details. With a gateway set, the steps and the visitor's network address are sent to it.
- **Limits:** the app remembers the last 200 runs in memory and lists up to 20 unmatched requests. A restart clears them. A request can have 300 characters, a summary fewer than 280.
- **Tests:** 14 tests cover the procedures, the two versions of the rules, the number check and the web calls. They pass.
- **Not included:** a real patient system, real bookings, user accounts and any medical judgement.
