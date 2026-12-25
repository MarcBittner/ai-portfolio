# AI readiness desk for an investment firm

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fund-ai-readiness-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

An AI lead must say which staff requests are safe to try. This app
scores the firm's readiness, sorts the requests into lanes, checks a tool's terms and drafts a
90-day plan.

**Live demo: [fund-ai-readiness-triage.demo.tanglement.ai](https://fund-ai-readiness-triage.demo.tanglement.ai)**

The firms, vendors, requests and figures are invented.

![Staff requests sorted into lanes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-ai-readiness-triage/docs/main.webp)

## Try it

Results are from a run with no model.

1. On **1. Readiness**, keep the first choice under **Firm**, a hedge fund sample. It reads "Pilot ready" and lists four missing controls.
2. Open **2. Triage requests** and press **Triage these requests**. One request can be piloted now, three wait for controls, and one is marked not now.
3. Press **Approve pilot** on the last card (U5) and it is refused. On U2 it asks for a reason.
4. Open **3. Vendor terms** and press **Review these terms**: the result is a fail. Pick the first entry under **Tool**, press again, and it passes.
5. Back on **1. Readiness**, set both governance answers to **in place** and triage again. U4 moves to pilot now.

## Screens

| Screen | What it does |
|---|---|
| Readiness | Twelve questions in six areas give a stage and the missing controls |
| Triage requests | Cards with a lane and the reason |
| Vendor terms | Four requirements, each with a result and any sentence relied on |
| 90-day plan | Controls and pilots by period, and a note to the managing partner |
| Eval | The keyword rules scored on 16 labelled requests |

## How the AI is kept honest

- **The model can tighten a reading, not loosen it.** It names sentences by number, and for its first 12 items code keeps the stricter data class and action. One exception: a request the rules read as public is not moved to internal. The limit: a higher reading by the model is only as good as the model.
- **A request the rules read as acting by itself cannot be approved.** Approving it is refused, with or without a reason. The limit: the rules are keyword patterns. "Buy stocks for us now please without asking." is read as a request to read.
- **A tool passes a requirement on a sentence from its terms.** No matching sentence counts against it, and the model can only turn a pass into a question for legal review. The limit: the rules read the first sentence on each topic with narrow patterns. "We are on our way to single sign-on." counts as met.
- **The model's part of the note is checked.** Code writes the figures. Model wording with a digit, "guarantee", "will save" or "proven" is rejected. The limit: these are plain text matches, and a number in words passes.

![A tool's terms reviewed against the requirements](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-ai-readiness-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> S[assess.py: score and controls]
  A --> T[triage.py: lanes]
  A --> V[vendors.py: terms]
  A --> R[roadmap.py: plan and note]
  A -. optional .-> L[llm.py: model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Model | A chat completions endpoint, optional |
| Page | One HTML file with inline script |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/fund-ai-readiness-triage
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m readiness_desk.evalrun
uvicorn readiness_desk.api:app --port 8080
```

To add the model, set `LLM_GATEWAY_URL` to the endpoint's base address, and `LLM_MODEL` if it needs a model name. The request carries no API key.

## Technical details

- **What is sent:** request sentences, tool terms or planned work go to the model.
- **Input:** the request box takes 16 to 1,500 characters. Pieces of 15 characters or fewer are dropped. At most 12 model items are read.
- **Lanes:** investor or non-public data needs more controls than internal data. A non-public request that does not act and has its controls is marked guarded. No reviewer is recorded.
- **Gate:** approving a card that waits on controls or on the requester needs 10 characters of reason, outer spaces aside. The server rebuilds lanes from the request text and answers sent. A caller that leaves out the model's readings gets the rules-only lane.
- **Eval:** the rules get both labels right on 12 of 16 and read 4 labels as safer than they are. The rules were written alongside most samples.
- **Failures:** an endpoint that times out or returns an error code falls back to the rules. A null reply text or a list as a requirement name gives a server error.
- **Size:** after the page triages over 12 sentences, its approve, park and plan calls fail.
- **Privacy:** no login. The log keeps the last 50 entries, is shared by all visitors and clears on restart.
- **Not included:** a database or accounts.
