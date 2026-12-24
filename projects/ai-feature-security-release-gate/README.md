# AI feature security release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-feature-security-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team adding AI to a learning platform needs to know whether a feature is safe to release.
This app checks a sample feature for three risks and says ship, ship with exceptions, or blocked.

**Live demo: [ai-feature-security-release-gate.demo.tanglement.ai](https://ai-feature-security-release-gate.demo.tanglement.ai)**

The features, students, records and attack texts are invented.

![A blocked release with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-feature-security-release-gate/docs/main.webp)

## Try it

1. The page opens on **Assignment feedback assistant**, which shows BLOCKED. All six attack texts reach an action such as changing a grade.
2. On finding TP-1 press **Request exception**: it gets a fix deadline. Do the same on PI-1: it is refused, because critical findings must be fixed.
3. Press **Apply fix and re-test** on each finding until the decision is SHIP.
4. Press **Course Q&A tutor**. Its settings filter sources after the model has read them, so it is still blocked. Press **Apply fix and re-test** and it ships.
5. Press **Reset this feature**, then **Write the note to the engineering leader**. The page shows a short note and says who wrote it.

## What it does

| Part | What it does |
|---|---|
| Pick a feature up for release | Chooses one of three sample features |
| Gate decision | Shows the decision, the findings and their fixes |
| Prompt injection test | Shows which attack texts reach an action, and why |
| Retrieval access test | Counts what reaches the model for four test users and names what should not |
| Release record | Gives the decision and findings as plain text |
| How good is a text filter on its own? | Scores the filter on sample messages |

## How the AI is kept honest

- **Code makes the release decision.** The gate reads each feature's settings and applies fixed rules. The limit: it does not test a running feature or a real search index.
- **The model under test is assumed to be fooled.** It is simulated as obeying whatever it reads. The limit: the six attack texts are few and written by hand.
- **A text filter is not trusted alone.** The sample filter catches three blunt attacks and none of three disguised ones, so the fix also adds a person's approval. The limit: a person can approve a bad action.
- **Critical findings take no exception.** Other findings can carry a fix deadline. The limit: an exception lives only in the page and is not signed or saved.
- **A model note is checked before it is shown.** It has to cite open findings and avoid phrases such as "can ship". The limit: "RA-1 means this is good to go." passes.

![Documents that reach the model before and after permission checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-feature-security-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> G[Gate rules]
  F[Sample features] --> G
  G --> R[Decision and record]
  A -.note only.-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with an inline script |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-feature-security-release-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn ai_feature_security_release_gate.api:app --port 8080
```

Open port 8080.

## Technical details

- **Findings:** prompt injection, retrieval access, unused tools, actions run by service accounts and tokens that live longer than 24 hours. They map to OWASP categories for language model applications.
- **State:** there is no database or sign-in. The page sends its fixes and exceptions with each review and note request.
- **Fixes:** they change a copy of the sample settings, then the tests run again.
- **Note:** with no open finding, no model is called. If the gateway refuses the connection, a template is shown. A bad gateway address or reply can end in a server error.
- **Model data:** with a gateway set, **Write the note to the engineering leader** sends any open findings, with the feature name and your forwarded address.
- **Not included:** a real model under attack, a real search system, or a connection to a build pipeline.
