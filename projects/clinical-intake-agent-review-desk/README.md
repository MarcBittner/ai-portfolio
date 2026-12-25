# Clinical intake agent and review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-intake-agent-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A patient writes to a clinic, and software proposes where they should go: self care, a
routine visit, a same-day visit or urgent escalation. A reviewer can approve or change
that proposal, and each version of the software is scored on how often it sends someone
too low.

**Live demo: [clinical-intake-agent-review-desk.demo.tanglement.ai](https://clinical-intake-agent-review-desk.demo.tanglement.ai)**

All patients are invented. This is not medical advice.

![An intake message with its tool trace and proposed disposition](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-intake-agent-review-desk/docs/main.webp)

## Try it

1. With case c01 selected, press **Run agent**. The trace shows a red flag and the proposal is urgent escalate.
2. Press **Ask live model**. The result then shows a source line.
3. Pick case c09 and press **Run agent**: the proposal is self care, below the label. Change the version to `v3-flags-and-meds` and run again: it becomes same day visit.
4. Choose another disposition and press **Edit**. The page reports the number of reviews. Leave **add to eval set** unticked, because ticking it changes the shared scores.
5. In the evaluation table, press **Check gate** on `v1-guideline-only` and on `v0-escalate-all`. On a freshly started server both show BLOCKED with reasons.

## What it does

| Part | What it does |
|---|---|
| Patient message | 24 invented cases in four groups: red flag, meds, routine and ambiguous |
| Agent result | Tool trace, proposed disposition, the case's label and where the answer came from |
| Clinician review | **Approve**, **Edit** or **Reject**, with an optional note |
| Evaluation | Accuracy, under-triage, over-triage and dangerous cases missed for four versions |

The agent runs its tools in a fixed order: a guideline lookup, then a red-flag screen and
a medication check in the versions that have them. The model does not choose the tools.

## How the AI is kept honest

- **A tool can set a floor under the model.** A model answer below the floor is raised to it. Limit: production does not run the medication check, so on c09 a model answer of self care is kept.
- **The red-flag screen is plain pattern matching.** Eight patterns run on the message. Limit: "crushing chest pain and sweating" raises no flag, and "I am not thinking about suicide" raises one.
- **A reply with no level in it is not used.** The rules' result is shown instead. Limit: "not urgent_escalate" is read as urgent escalate, and a reply whose content is null can make the request fail.
- **The gate counts dangerous misses apart from accuracy.** A version that under-triages a case in the built-in red-flag group is blocked. Limit: reviewed cases are not in that group, the scores cover the rules only, not the model, and passing does not change which version is production.
- **Agreement counts approvals.** Only **Approve** counts as agreeing, and it has to keep the proposed disposition. Limit: the server takes that proposal from the request and does not check it against a run.

![The evaluation table with a version blocked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-intake-agent-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py]
  A --> G[agent.py: tool loop]
  G --> T[tools.py]
  T --> D[data.py: cases and rules]
  G -.optional.-> M[llm.py: model gateway]
  A --> E[evals.py: scores and gate]
  E --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| State | Reviews and added cases, in memory |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest, ruff and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/clinical-intake-agent-review-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m intake_desk.cli eval
uvicorn intake_desk.api:app --port 8044   # open http://127.0.0.1:8044
```

`python -m intake_desk.cli gate v1-guideline-only` exits with 1 because that version is
blocked. For a model answer, set `LLM_GATEWAY_URL` to a gateway that accepts
chat-completions requests. The request sends no key and no model name.

## Technical details

- **Rules:** 10 guidelines, 8 red-flag patterns and 4 drug interaction rules. The medication check knows a short list of drug names, so a brand name such as Advil is missed.
- **Scores:**

| Version | Accuracy | Under-triage | Over-triage |
|---|---|---|---|
| `v0-escalate-all` | 33% | 0 | 67% |
| `v1-guideline-only` | 46% | 12 | 4% |
| `v2-red-flag-screen` (production) | 79% | 4 | 4% |
| `v3-flags-and-meds` | 92% | 1 | 4% |

- **Gate:** it blocks a red-flag under-triage, more under-triage than production, over-triage above the 35% cap, or a drop in accuracy beyond a small margin. The rates are rounded to three decimals first.
- **Known gap:** `v3-flags-and-meds` still under-triages c22, a child with three days of fever.
- **Shared state:** the last 20 reviews, with messages and notes, can be read by any visitor at `/api/review`. Cases added to the eval set change the scores for everyone until a restart.
- **Privacy:** with the model on and a gateway set, the age and message are sent to it, with an address or visitor id taken from the request. Do not type real patient details.
- **Data:** the labels are written into `data.py` with the cases.
- **Not included:** sign-in, a database or a real patient record.
