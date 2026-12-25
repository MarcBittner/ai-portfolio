# A design check for AI features on clinical trial data

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-ai-reference-architecture-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

Before a team adds an AI feature to a clinical trial system, someone has to check that patient data
is protected and a person approves changes. This app runs that check against ten written rules.

**Live demo: [clinical-ai-reference-architecture-review.demo.tanglement.ai](https://clinical-ai-reference-architecture-review.demo.tanglement.ai)**

All features and studies are invented.

![A proposed feature with its verdict and rule table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-ai-reference-architecture-review/docs/main.webp)

## Try it

1. The page opens on a data-query assistant that passes.
2. Press **RAG leaks unblinded data**. The verdict is BLOCK and rule R3 shows as failed, with the fact that failed it.
3. Press **Unknown fact: abstain**. The verdict is NEEDS-INFO, because one fact is missing.
4. In the facts box set `audit_trail` to `false` and press **Run the check**.
5. Press **RAG leaks unblinded data**, tick the box asking the shared free model to explain, and press **Run the check**. A readable reply is marked verified or rejected.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Loads one of fifteen described features, with shortcut buttons for five |
| Facts | The feature's facts as text you can edit |
| Run the check | Shows the verdict and a line for each of the ten rules |
| Explanation | A short note on the verdict written by code, plus the model's if asked |
| Run the labelled-case eval | Compares the verdicts on the fifteen cases with the expected ones |

## How the AI is kept honest

- **Code decides the verdict.** With a fact missing and the rest well formed, the verdict is needs-info. The limit: the check reads what you declare, not the system itself.
- **The model only explains failures.** It is asked only when you tick the box and the verdict is block or review. The limit: it may word the reason badly and the check will not notice.
- **A rule number alone in brackets is compared with the failed rules.** The limit: the text is still shown, and claims or rule numbers written any other way are not checked.

![The model's explanation marked as verified](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-ai-reference-architecture-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app] --> R[Rule check] --> A
  S[Rules and cases file] --> R
  A -->|block or review, if asked| G[Model gateway] --> V[Rule number check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Rules and cases in one JSON file |
| AI | An optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Bash and Python 3.11 or later.

```bash
cd projects/clinical-ai-reference-architecture-review
./run.sh setup
. .venv/bin/activate
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8040. To use a model, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions`. The app sends it no key and no model name. Without it the model box is switched off.

## Technical details

- **Rules that block:** model calls go through one shared gateway, patient data is de-identified before the prompt, search is limited by study and by who may see treatment arms, a person approves writes to clinical systems, and AI-assisted actions leave an audit record.
- **Rules that ask for review:** answers cite source records, a test set gates releases, monitoring includes drift, inputs and outputs have guardrails, and a fallback model or reduced mode exists.
- **Privacy:** when the model is asked, the verdict, failing rules and their facts go to the gateway, with a visitor ID that is usually the caller's network address.
- **Loose value matching:** the number 1 counts as true, a fallback of `false` counts as present, and monitoring passes as text containing drift or a list with the item drift.
- **Bad input:** some values of the wrong kind, such as a number for monitoring, fail the request. Others still get a verdict.
- **Changing rules:** rules and cases live in `spec.json`, so a standard can change without editing code.
- **Tests:** the check command fails if accuracy on the cases drops below the stored figure. The cases were written with the rules, so this catches breakage only.
- **Main routes:** `/`, `/health`, `/api/check`, `/api/cases`, `/api/rules`, `/api/eval`.
- **Not included:** no scan of real code or systems, no accounts and no saved reviews.
