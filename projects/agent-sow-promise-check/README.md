# Can delivery keep what this statement of work promises?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-sow-promise-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An architect selling an AI agent project can win the deal with a sentence that delivery cannot keep.
This app reads the statement of work (SOW) sentence by sentence and compares it with what discovery found.
It shows the promises at risk, safer wording, and whether the price covers the work.

**Live demo: [agent-sow-promise-check-demo.tanglement.dev](https://agent-sow-promise-check-demo.tanglement.dev)**

All clients, figures and contract text are invented.

![A statement of work with blocked sentences and safer wording](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sow-promise-check/docs/screenshot.png)

## Try it

1. Open the page. For **Power utility, invoice holds** the banner reads **Do not send**, and the fee of $120,000 is below the $144,000 delivery cost. Press **Use this wording**.
2. Under **Price and contract shape**, press **Split into discovery and capped build**. The banner now shows discovery at $83,077 and the build capped at $138,462.
3. Press **Fix every flagged line**. The banner turns to **Ready to send**.
4. In the discovery table, on **Match invoice to order and receipt**, type 99.5 in **Prototype accuracy %**. **Because** says 1182 labelled cases are needed. Type 2000 in **Labelled cases**. **Agent may** changes to **Acts alone** and discovery falls to $66,462. The banner turns to **Fix before sending**, because the text still says $83,077. Press **Fix every flagged line** again.
5. Press **Draft scope section**. A scope text appears, marked as a model's or as **Rule-based draft (no model)**.

**Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| Verdict | Do not send, fix before sending, or ready to send, with the price next to the cost |
| Statement of work | Flags sentences about autonomy, accuracy, timeline, guarantees, integration and open scope, and a price that does not match. Offers missing client duties, acceptance and price clauses |
| Price and contract shape | Person-days and weeks with and without a risk buffer, the lowest fee that keeps the margin, and the client's payback |
| Discovery table | One row per workflow step, with how far the agent may go and why |
| Bring your own pursuit | Edit the SOW text and steps, or load a pursuit as JSON |

## Why it is built this way

- **A mistake that cannot be undone needs a person.** More test data does not open up unattended payment. You mark which steps those are.
- **An accuracy target needs enough test cases.** An exact binomial test at 95% confidence gives the number of labelled cases, if the agent scores as it did in the prototype. A target at or above the prototype score is flagged.
- **The safer wording passes the same check.** Rewrites use the discovery facts, and a test tries them against 150 random sets of steps. It is not legal advice.
- **One fixed fee over unproven work is not called ready.** Screen automation or too few test cases lead to a fixed discovery and a capped build. What counts as too few is a fixed rule.
- **A model draft is checked before it is shown.** It is rejected if it uses a figure that is not in the facts, contains a flagged sentence, omits client duties or acceptance, or does not say who approves a held step. Then the rule draft is shown, with the reason. A promise in words the patterns do not know can still pass.

![Price, autonomy limits and the reason for each, after new test data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sow-promise-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|pursuit as JSON| A[FastAPI app]
  A --> R[rules.py: promises, limits, price]
  A --> D[ai.py: scope draft]
  D -->|optional| M[OpenAI-compatible model]
  D -->|same check| R
```

The browser tab holds the pursuit and sends it with each request.

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Front end | One HTML page, plain JavaScript and CSS |
| Model | OpenAI-compatible gateway, optional |
| Tests | pytest and ruff |

## Run it

Needs Docker.

```bash
docker build -t agent-sow-promise-check .
docker run -p 8080:8080 agent-sow-promise-check
# optional model: add -e LLM_GATEWAY_URL=https://your-gateway before the image name
```

Then open http://localhost:8080. The app sends no key and no model name. The gateway supplies both.

Tests, with Python 3.11: `pip install -e '.[dev]'`, then `pytest -q`.

## Technical details

- **Privacy:** the server stores nothing. Edits stay in the browser tab and survive a reload. **Draft scope section** sends the title and step facts to the model, if one is connected.
- **Limits:** SOW text up to 12,000 characters, 1 to 12 steps, requests up to 100 KB.
- **How sentences are read:** pattern matching in English. It can miss a promise worded another way, or flag a harmless one.
- **Effort model:** fixed day counts in `rules.py`, times 1.2 to 1.7 for the risk buffer. Replace them with your own history. Weeks assume the work divides evenly over the team.
- **Client value:** assumes 60% of the time is saved where a person approves and 30% where the agent suggests.
- **Thresholds:** to act alone, 95% accuracy if a mistake is easy to undo and 99% if it is costly.
- **Not included:** sign-in, Word or PDF files, other currencies, a connection to a CRM.
