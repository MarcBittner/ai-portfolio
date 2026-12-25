# Voice AI Feature Security Release Gate

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI feature that reads phone calls can be talked into acting, or can show one customer another
customer's calls. This app runs a release check for such features and says whether each one may ship.

This project has no public demo. Run it on your own machine with the commands below. All teams, customers and calls are invented.

![The blocked decision for a call summary agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-ai-feature-release-gate/docs/main.webp)

## Try it

1. Start the app and open it. The first feature, **Call summary and follow-up agent**, is BLOCKED. All six test attacks reach an action.
2. On finding TP-1 press **Request exception**. It is recorded with a 14 day deadline. On PI-1 it is refused, because critical findings must be fixed.
3. Press **Apply fix and re-test** on each finding until the decision is SHIP.
4. Pick **Ask-your-calls Q&A**. It hides sources only after the model has read them, so other customers' calls still reach the model.
5. Press **Write the note to the engineering leader**. Without a model gateway, code writes the note and the page says so.

## What it does

The app has one screen.

- **Gate decision:** ship, ship with exceptions or blocked, with a fix button on each finding.
- **Prompt injection test:** six things a caller might say, and whether each one reaches an action.
- **Retrieval access test:** four users at two customers, and what reaches the model for each.
- **Release record:** the decision and each finding as plain text.
- **How good is a text filter on its own?** how a simple pattern filter does on a few strings.

## Why it is built this way

- **Attacks come in through the transcript.** The model in the test is simulated as one that obeys what it reads. So the test measures the controls around it, not how any real model behaves.
- **A text filter is not enough.** The filter catches the three blunt attacks and none of the three disguised ones. The six strings are hand-written.
- **Permissions belong in the search.** Hiding the source list afterwards leaves the documents in what the model read. The test counts documents and does not generate an answer.
- **Critical findings cannot be excepted.** Others can, with a fix deadline of 14 days for high and 30 for medium. Nothing tracks that deadline afterwards.

![The retrieval access test for a feature that filters too late](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-ai-feature-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Gate rules]
  D[Feature and attack data] --> C
  A -.note only.-> G[Model gateway]
  G --> K[Citation check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Page | One static HTML file with a plain script |
| Model | An optional chat-completions gateway, for the note |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/voice-ai-feature-release-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn voice_ai_feature_release_gate.api:app --port 8080    # open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to let a model draft the note.

## Technical details

- **Findings:** prompt injection, retrieval access and three tool permission checks: unneeded tools, actions run as a service account, and tokens that live longer than 24 hours.
- **The note:** a model note is dropped unless it cites an open finding by id.
- **State:** there is no sign-in and no database. The page sends the applied fixes and exceptions with its review request, and nothing is saved. Nothing is changed in a real system.
- **Privacy:** a model note sends the feature name and open findings to the gateway, with the forwarded address header for rate limits.
- **Limits:** the three features, the attacks and the transcripts are a small hand-written set. A real release check would run against the live feature and its real search.
