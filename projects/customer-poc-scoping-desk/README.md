# From call notes to a proof-of-concept charter

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

After a first technical call, an architect has to turn loose notes into a plan the customer
can agree to. This app pulls facts from the notes, compares four ways of porting old
numerical code, lists the doubts to test and drafts the proof-of-concept charter.

There is no live demo at present. All call notes are invented.

![Facts pulled from call notes, each with its sentence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-poc-scoping-desk/docs/main.webp)

## Try it

Start the app with the commands under Run it, then open http://localhost:8080 in a browser.

1. Press **1. Radar signal chain, MATLAB prototype to embedded GPU**. Options B and C are eliminated, each with a reason, and option A leads.
2. In the charter, read the kernel count, six, then the work packages and the go / no-go gates.
3. In the notes, change "10 weeks" to "4 weeks" and press **Scope the proof of concept**. The charter cuts the scope to four kernels and says so.
4. Press **2. Ada flight-control routines to a modern language**. Ada is not a supported input for option A, so the leader is marked unproven and a test is listed.
5. Press **3. Thin notes from a first meeting**. Seven open questions appear. The options are still ranked, on very little.

## What it does

The page has these parts.

- **Discovery notes:** three samples, or your own text.
- **What discovery established:** facts and limits with a quoted sentence from the notes (not always the best one), criteria weights and open questions.
- **Trade study:** four options, eliminations, scores, short technical tests called spikes and the weight changes that would change the leader.
- **Charter:** scope, interfaces, success measures, work packages and gates.
- **Summary:** a short statement of the result.

A second button asks a language model for extra questions and a summary.

## How the AI is kept honest

- **The model has no say in scores or scope.** Rules in code pick the facts, score the options and size the charter. The option scores are fixed numbers written for this demo, not measurements.
- **A model question must quote the notes.** The quote has to appear in them, and the question's digits must appear in the quote. The question itself can still be a poor one.
- **A model summary is not fact-checked in words.** A digit that is not in the computed facts, or a summary over 600 characters, gets the built-in summary instead. It can still name the wrong option.
- **Some limits remove options before scoring.** An option that needs a hosted service is dropped for an air-gapped or classified site. A real-time limit removes nothing. Limits are found by keyword, so one worded differently is missed.

![The trade study with two options eliminated](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-poc-scoping-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|notes| A[FastAPI app]
  A --> D[Keyword discovery] --> T[Trade study] --> C[Charter]
  A -.optional.-> M[Model gateway] --> K[Checks on reply] --> B
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file |
| Model | Optional, through a gateway set with `LLM_GATEWAY_URL` |
| Data | Sample notes written in the code; no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn pocdesk.api:app --port 8080
```

## Technical details

- **Capacity:** at most six kernels. A timeline written in digits followed by "weeks" can cut that number. The work packages can add up to more than the engineers' capacity.
- **Without a gateway:** the model button says only the rule-based result is available.
- **Input:** notes of 20 to 6000 characters. Notes with no recognised fact or limit are turned down.
- **Privacy:** the app's code does not save notes. With a gateway set, the model button sends them to it.
- **Evaluation:** `GET /api/eval` checks the three samples against expected results written by hand.
- **Not included:** sign-in, stored engagements and any run of the porting tools.
