# Specialty Surgical Intake Agent Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://specialty-surgical-intake-agent-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A surgery practice gets patient messages that range from a sore wrist to a possible blood clot. This app proposes where each one should go (self care, routine visit, same-day visit or urgent escalation), lets a reviewer approve or change it, and scores agent versions against labelled cases.

**Live demo: [specialty-surgical-intake-agent-desk.demo.tanglement.ai](https://specialty-surgical-intake-agent-desk.demo.tanglement.ai)**

All patients are invented. This is not medical advice.

![A patient message with the tool trace and the proposed disposition](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/specialty-surgical-intake-agent-desk/docs/main.webp)

## Try it

1. Pick case c01 (chest pain after a knee replacement) and press **Run agent**. The trace shows a red flag for a possible clot in the lung, and the proposal is urgent escalate.
2. Pick c09 (ibuprofen on a blood thinner) and press **Run agent**. The production version proposes a routine visit, and the page shows the label as same day visit.
3. Choose "v3-flags-and-meds" in the version list and run it again. The medication check finds the pair and the proposal becomes same day visit.
4. In the evaluation table, press **Check gate** on the "v1-guideline-only" row. It is blocked for under-triaging 8 of 8 dangerous cases.
5. Press **Ask live model**. When a model answers, the trace adds a line for it. With no gateway set, the page shows the rules result.

## What it does

| Part | What it does |
|---|---|
| Patient message | Picks one of the labelled cases and a version, then runs the rules or asks a model |
| Agent result | Shows the tool trace, the proposal, the label and where the answer came from |
| Clinician review | Approve, edit or reject, with a note and an option to add the case to the eval set |
| Evaluation | Accuracy, under-triage, over-triage and missed dangerous cases for four versions, with a gate check for versions not in production |

## How the AI is kept honest

- **A tool floor holds over the model.** When the red-flag screen, or the medication check in v3, sets a floor and the model answers lower, code raises the answer. The limit: the screen is a short list of text patterns. "My chest hurts since surgery" matches none, and with no floor the model can answer lower than the guideline.
- **The gate blocks a version that under-triages a built-in red-flag case.** It also checks for more under-triage than production, a cap on over-triage and a drop in accuracy. The limit: it scores the rules on a small set, not the model, cases that reviewers add do not count as red flags, and its verdict does not deploy or hold back anything.
- **A text reply with no disposition word is rejected.** The rules result is shown instead. The limit: a reply containing a code such as urgent_escalate counts, even "not urgent_escalate", and the model's stated reason is not checked.
- **A reviewed case can join the evaluation set.** Tick "add to eval set" before you press Approve, Edit or Reject. The limit: there is no sign-in, the set is shared by visitors of one server and a restart drops the added cases.

The version marked as production, v2, has no medication check. It under-triages the four drug-interaction cases that v3 catches. Even v3 under-triages c22, a child with a bent forearm.

![The evaluation table with a blocked gate and its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/specialty-surgical-intake-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> G[agent.py]
  G --> T[tools.py: guideline, red flags, medication]
  G --> L[llm.py] -->|LLM_GATEWAY_URL| M[Model gateway]
  A --> E[evals.py: scores and gate]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| State | In memory: reviews and added cases |
| AI | A chat completions request to a gateway you configure |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and bash. Run these from this project's folder.

```bash
./run.sh setup
./run.sh test
.venv/bin/python -m surgical_intake.cli eval
.venv/bin/python -m surgical_intake.cli gate v1-guideline-only   # blocked, exits 1
./run.sh serve
```

Open http://127.0.0.1:8048. To ask a model, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` and picks the model.

## Technical details

- **Tools:** 9 guidelines matched by keywords, 8 red-flag patterns and 4 drug-interaction rules. The patterns do not read negation, so "no chest pain since my surgery" raises a flag.
- **Data:** 24 invented cases in four groups: red flag, medications, routine and ambiguous.
- **Privacy:** when you ask a model, the patient's age and message, the matched guideline, any safety floor, and your network address (or an x-visitor-id header you send) go to the gateway.
- **Review record:** the server takes the agent's proposal from what the page sends back and does not check it against the run.
- **Free text:** the server also accepts a typed message of up to 600 characters. The page offers the listed cases.
- **Not included:** authentication, a database, and any link to a patient record or messaging system.
