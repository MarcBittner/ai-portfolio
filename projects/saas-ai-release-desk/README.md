# Release desk for AI features

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://saas-ai-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company with several software products wants AI features in them. Someone has to decide which
features are safe to ship, which model each one uses and whether the bill fits the budget. This
app checks each feature, blocks the ones that fail and writes a short update for leaders.

**Live demo: [saas-ai-release-desk.demo.tanglement.ai](https://saas-ai-release-desk.demo.tanglement.ai)**

All products, customers, figures and model answers are invented.

![The roadmap with a blocked feature and its test cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-ai-release-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Under **Roadmap across products** you see five AI features and why some are blocked.
2. Press **Claim file summary**. With the small model, three of the five checks fail. One test answer uses another customer's claim.
3. Set **Model** to Mid-size model and press **Run release gate**. All five checks pass.
4. Set **Requests per month** to 500000 and run the gate again: the cost is over budget. Set it back to 120000 and run it.
5. Press **Approve release**, then **Write executive update**. The feature is now live and the update says so.

## What it does

| Part | What it does |
|---|---|
| Summary tiles | Features live, features passing, monthly model cost and budget |
| Roadmap | Feature, product, quarter, stage, model, cost and gate result |
| Release gate | Accuracy, customer data isolation, unsupported figures, response time and cost |
| Test cases | Each question, the recorded answer and what is wrong with it |
| Executive update | A text summary built from the current gate results |
| Tool server | Two read-only tools for other AI programs at `/mcp` |

## Why it is built this way

- **A release needs all five checks to pass.** A cheap model cannot win on price alone. Accuracy needs at least 90 percent of the test cases.
- **The server runs the gate again before releasing.** A greyed-out button is only a convenience. The server does not ask who is pressing it.
- **The checks are plain code, not a second model.** The same model and volume give the same result, with the reason. They look for required phrases and copied figures, and do not judge wording.
- **The tool server cannot release.** Its two tools list features and run the gate.

![All five checks passing for the mid-size model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-ai-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[AI program] -->|JSON-RPC| A
  A --> G[Release gate]
  D[Recorded answers and prices] --> G
  A --> S[Feature state in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | HTML, CSS and a short script, no build step |
| Data | Sample data in code, state in memory |
| Model | None is called; answers are recorded samples with planted faults |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m releasedesk
```

Then open http://localhost:8080.

## Technical details

- **Leaks:** each recorded answer carries the list of records it used. A leak is a record in that list owned by another customer. The text itself is not searched.
- **Unsupported figures:** a number in the answer must appear in the listed records or the question. A figure copied from a leaked record therefore counts as a leak, not as unsupported.
- **Cost and speed:** prices per million tokens and response times are invented and fixed per model size.
- **State:** shared by all visitors and reset on restart.
- **Tool server:** a small subset of the Model Context Protocol over HTTP; some badly shaped parameters end in a server error.
- **Not included:** sign-in, stored results and calls to a real model.
