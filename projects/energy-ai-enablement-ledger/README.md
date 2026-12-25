# AI enablement ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://energy-ai-enablement-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has several AI tools inside it and needs to know which ones to keep. This page
shows, for each tool, who uses it, what time it saves, what it costs and how it did on
its tests. Short written rules then say what to scale, fix, stop or retire.

**Live demo: [energy-ai-enablement-ledger.demo.tanglement.ai](https://energy-ai-enablement-ledger.demo.tanglement.ai)**

The company, its tools, usage figures and test results are invented.

![The ledger with a decision for each of six tools](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/energy-ai-enablement-ledger/docs/main.webp)

## Try it

1. The row "Dispatch incident summaries" is already selected. It is marked "Stop" because one safety check passed 18 of 20.
2. Press **Try the fix**. The page applies the recorded result for that change and the decision becomes "Scale".
3. Press **Run the six cases**. Household messages are sent to a queue one at a time and marked. If a model answered each case, a score under 90% says it would not ship.
4. Under "4. Roadmap: what to build next", tick the boxes for "personal data redaction" and "eval harness". More tools move into "First 90 days".
5. Press **Write the update**. Code writes the figures. A model may add a suggested first step.

## What it does

| Part | What it does |
|---|---|
| The ledger | Six tools with test pass rate, weekly cost, users, hours saved and a decision |
| Tool detail | The reason for the decision and each test group |
| Run an eval live | Six messages with known answers, routed by a model and marked by code |
| What to build once | Parts that two or more tools still build for themselves |
| Roadmap | Six tools not built yet, placed in one of three periods |
| Update for leaders | A summary written from the ledger, with an optional suggestion |

## How the AI is kept honest

- **One failed safety case stops a tool.** A high average does not outweigh it. The limit: the test results are recorded sample data, and only groups marked as safety count this way.
- **The model never sets a decision or the roadmap.** Both are short rules in code. The limit: the rules use fixed thresholds that a team would need to choose for itself.
- **A routing reply must name one queue.** A reply with none of the queue words, or two of them, fails. The limit: code looks for the exact words, so "not a hazard" counts as "hazard" and a plural is not seen.
- **A suggestion with a digit is thrown away.** The same goes for the plain dollar and percent signs. The limit: a number written as a word or another sign gets through, and nothing checks the advice against the decisions.

![The six routing cases after a live run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/energy-ai-enablement-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Sample data] --> E[Rules in code]
  A --> E
  A -->|if configured| M[Model gateway]
  M --> C[Code marks or filters the reply]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Rules | Plain Python |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| Data | Python lists in the source, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/energy-ai-enablement-ledger
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src uvicorn ledger.api:app --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to use a model. Without it the keyword rule routes the messages and the update has no suggestion.

## Technical details

- **Decision rules, first match wins:** "Stop" if a safety group has a failure. "Fix quality" if another group is under 90%. "Retire" if under 40% of eligible people use it and the time it saves is worth too little for its cost. "Fix adoption" if under 40% use it. Otherwise "Scale".
- **Roadmap rules, first match wins:** a tool that controls devices goes to months 7 to 12. A tool missing a shared part goes to months 4 to 6. The rest go to the first 90 days. Within a period, most estimated hours saved comes first.
- **Model calls:** only the routing test and the suggestion. The reply limit is 8 tokens for routing and 60 for the suggestion.
- **Fixes:** two tools have a proposed fix. Pressing the button swaps in recorded results. No prompt or tool is changed.
- **Privacy:** no sign-in. The gateway gets a fixed instruction with a sample message or the list of decisions. It also gets an id header, taken unchecked from the start of the forwarding header or else the client address.
- **Limits:** one cost per run and one minutes-saved estimate for each tool. Nothing is measured from real use.
- **Not included:** a connection to real usage logs, billing or a test runner.
