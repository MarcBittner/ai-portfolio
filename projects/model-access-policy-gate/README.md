# Checking a team's request to use an AI model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-access-policy-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team asks for access to an AI model, and someone has to check where patient data would go, what
it would cost and what gets logged. This app lists the problems with a request, proposes a fix,
tests the fix against the rules and lets a person approve it.

**Live demo: [model-access-policy-gate.demo.tanglement.ai](https://model-access-policy-gate.demo.tanglement.ai)**

The requests, prices, limits and provider terms are invented.

![A request with its findings and a proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-access-policy-gate/docs/main.webp)

## Try it

1. Press **Chart summarizer on a public API**. Patient data goes to a provider with no signed agreement, with no fallback, raw logging and too high a quota.
2. Press **Ask the model**. The label says who answered, and each rule reads pass or FAIL.
3. Press **Try a risky change by hand**, then **Approve**. It is refused with the reasons.
4. Press **Code assistant over budget**, then **Use the rule planner**. It picks cheaper providers. Press **Approve** to see the route config.
5. Press **Run evaluation** for the offline cases.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Four sample requests and a form you can edit |
| Findings | Cost, budget, quota and each blocking problem |
| Proposed change | From the model, the rule planner or a preset risky change, with rule results before approval |
| Approved output | A route config and the last audit entries |
| Evaluation | Offline cases for the analysis, the rules and the rule planner |

## How the AI is kept honest

- **A model only proposes.** Code tests its change, and **Approve** is refused when a rule fails. Limit: there is no sign-in, so the person approving is not identified.
- **A fix may not relabel the data to pass.** Separate rules also refuse logging switched off, a removed fallback and a quota above the one asked for. Limit: the rules do not check that the declared data class is right.
- **A model gets at most two tries.** A blocked first answer leads to a second request that states the reasons, and a blocked second answer is shown. Limit: an answer of an unexpected shape may give an error.
- **Cost is judged on the failover path too.** The dearer of the two providers is compared with the budget. Limit: prices are one invented figure per provider.
- **It works without a model.** A rule planner answers and the label says so. Limit: its change can also be blocked.

![A risky change refused, with the failed rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-access-policy-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> F[Findings]
  A --> M[Model gateway, optional]
  A --> R[Rule planner]
  M --> V[Rules on the change]
  R --> V
  V --> P[Approve: route config and audit list]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML page with its own script |
| Model | A chat-completions gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest and the offline evaluation |

## Run it

Needs Python 3.11 or later with venv.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m maccess.evaluate
# export LLM_GATEWAY_URL=http://your-gateway   (optional)
uvicorn maccess.api:app --port 8000
```

## Technical details

- **Patient data rule:** it may go only to a provider with a signed agreement that is hosted in the US, must have identifiers redacted and may not be logged raw.
- **Other rules:** a fallback provider, a quota of at most 600 requests a minute, logging switched on and cost within the monthly budget.
- **Five providers** are listed in the code, each with a region, a price and whether an agreement is signed.
- **State:** the newest 200 proposals and 50 audit entries are held in memory.
- **Not included:** loading the route config into a real gateway, and scoring the live model. The evaluation covers only the offline paths.
