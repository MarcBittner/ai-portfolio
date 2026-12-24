# Can delivery keep what this statement of work promises?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-sow-promise-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An architect selling an AI agent project can win the deal with a sentence that delivery can never keep.
This app reads the statement of work sentence by sentence, compares it with what discovery found,
says which promises will fail and what to write instead, and checks that the price covers the work.

**Live demo: [agent-sow-promise-check-demo.tanglement.dev](https://agent-sow-promise-check-demo.tanglement.dev)**

All clients, figures and contract text are invented.

![A statement of work with blocked sentences and safer wording](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sow-promise-check/docs/screenshot.png)

## Try it

1. Open the page. For **Power utility, invoice holds** the banner reads **Do not send**, and the fee of $120,000 is below the $144,000 delivery cost. The first sentence is already open. Press **Use this wording**.
2. Under **Price and contract shape**, press **Split into discovery and capped build**. The banner now shows discovery at $83,077 and the build capped at $138,462.
3. Press **Fix every flagged line**. The banner turns to **Ready to send**.
4. In the discovery table, on **Match invoice to order and receipt**, type 99.5 in **Prototype accuracy %**. **Because** says 1182 labelled cases are needed. Type 2000 in **Labelled cases**. **Agent may** changes to **Acts alone** and the discovery price falls to $66,462.
5. Press **Draft scope section**. A scope text appears, marked as written by a model or as **Rule-based draft (no model)**.

**Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| Verdict banner | Do not send, fix before sending, or ready, with the price next to the cost |
| Statement of work | Flags sentences about autonomy, accuracy, timeline, guarantees, integration and open scope. Adds missing client duties, acceptance and price clauses |
| Price and contract shape | Person-days and weeks at even odds and 80% safe, the lowest fee that keeps the margin, and the client's payback |
| Discovery table | One row per workflow step, with how far the agent may go and why |
| Your own pursuit | Edit or open SOW text, edit steps, or load the whole pursuit as JSON |

## Why it is built this way

- **A mistake that cannot be undone always needs a person.** No amount of test data unlocks unattended payment.
- **Accuracy has to be provable.** The app uses an exact binomial test at 95% confidence to find how many labelled cases show a target, given how well the prototype did. A target at or above the prototype score cannot be shown at all.
- **The safer wording passes the same check.** Rewrites are built from the discovery facts, and a test tries them against 150 random sets of steps.
- **One fixed fee over unproven work is never called ready.** Screen automation or too few test cases lead to a fixed discovery and a capped build.
- **A model cannot slip a promise in.** It only drafts the scope section. The draft is rejected if it uses a figure that is not in the facts, contains a flagged sentence, omits client duties or acceptance, or forgets the human approval. The rule draft is shown instead, with the reason.

![Step facts, autonomy limits and price](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sow-promise-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|pursuit as JSON| A[FastAPI app]
  A --> R[rules.py: promises, limits, price]
  A --> D[ai.py: scope draft]
  D -->|optional| M[OpenAI-compatible model]
  D -->|same check| R
```

The browser holds the pursuit and sends it with each request. The server keeps nothing.

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Front end | One HTML page, plain JavaScript and CSS |
| Model | Any OpenAI-compatible endpoint, optional |
| Tests | pytest and ruff |

## Run it

Needs Docker.

```bash
docker build -t agent-sow-promise-check .
docker run -p 8080:8080 agent-sow-promise-check
# optional model: add -e LLM_GATEWAY_URL=https://your-endpoint
```

Tests, with Python 3.11: `pip install -e '.[dev]' && ruff check src tests && pytest -q`.

## Technical details

- **Privacy:** nothing is stored. Visitors cannot see each other's edits, and a restart loses nothing.
- **Limits:** SOW text up to 6,000 characters, 1 to 12 steps, requests up to 100 KB. Invalid input is refused with a sentence, and the form goes back to its last good state.
- **How sentences are read:** pattern matching in English. It can miss a promise worded another way, or flag a harmless one. "No pattern found" is not a legal review. A step is matched to a sentence by its keywords, otherwise every step counts.
- **Effort model:** fixed day counts per interface type, consequence and shared work, in `rules.py`. They are assumptions to replace with a team's own history.
- **Thresholds:** an unattended step must show 95% accuracy if a mistake is reversible and 99% if it is costly.
- **Data:** two invented pursuits in `samples.py`.
- **Not included:** sign-in, document formats other than plain text, currency other than dollars, a connection to a CRM.
