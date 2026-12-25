# Release readiness and rollback desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-readiness-rollback-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team about to ship a new version of an AI service needs to know who still owes what, and what
happens if it goes wrong. This desk answers both for invented releases.

**Live demo: [release-readiness-rollback-desk.demo.tanglement.ai](https://release-readiness-rollback-desk.demo.tanglement.ai)**

All releases, people and traffic figures are invented.

![A release that is not ready, with the owner of each open item](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-readiness-rollback-desk/docs/main.webp)

## Try it

1. Press **Not ready**. The verdict is NO-GO with 3 items open, each with an owner and a next step.
2. Press **Ask the model to review**. With a model connected, a table shows what the rules and the model each found in the rollback plan.
3. Press **Agent answers get worse**, then **Approve and start canary**. The release is rolled back. Press **Draft the customer update**.
4. Press **Three-minute blip**, then **Approve and start canary**. The short spike does not roll it back.
5. Press **Customer-managed cluster**, then **Approve and start canary**. It stops and waits for the customer. Type a time in the change window field and press the button again.

## What it does

| Part | What it does |
|---|---|
| Pick a release | Six invented releases, one clean and others with a problem to find |
| Readiness: who owes what | Nine criteria, each with an owner and the evidence behind it |
| Rollback plan, reviewed by a model | Checks the plan for target, trigger, decider and data |
| Ship it behind the burn gate | Simulates a canary and promotes, rolls back or holds |
| What ships through Git | Shows the deployment and alert files |
| Where the team should invest next | Ranks past failure causes by recovery time |
| Does the gate work? | Runs labelled checks and shows the score per class |

## How the AI is kept honest

- **Code decides GO or NO-GO.** The model's review is shown beside the rules and cannot change the verdict. The limit: the rules match words, so a plan can name an element without meaning it.
- **A model quote has to appear in the plan.** A quoted sentence that is not in the plan is not shown. The limit: the check ignores capitals, spacing and some punctuation, and does not judge meaning.
- **The customer draft gets a digit check.** A draft whose digit groups do not match ones in the facts is replaced by the facts. The limit: the commit id counts as part of the facts, the draft may be trimmed at a full stop, and wrong words pass.
- **It runs with no model gateway.** A label then says the review is rules only, and the draft shows the plain facts.

![A canary rolled back on burn rate, with the revert it proposes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-readiness-rollback-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Readiness rules]
  A --> C[Simulated canary and burn gate]
  C --> F[Git files and revert]
  A --> M[Plan review and update draft]
  M -. optional .-> L[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its own script |
| Data | Sample releases in the code, no database |
| AI | A chat model behind a gateway, optional |
| Tests | pytest and labelled checks |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/release-readiness-rollback-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m readiness.evaluate
uvicorn readiness.api:app --port 8042   # open http://127.0.0.1:8042
```

Set `LLM_GATEWAY_URL` to get model reviews and drafts.

## Technical details

- **Burn gate:** a canary stops when error-budget burn is 6 or more over both 30 and 5 minutes. Traffic goes 10, 50, 100 percent over a simulated hour.
- **Measures:** requests that succeed, answers that start quickly and agent tasks completed correctly.
- **Rollback:** when a canary trips on a hosted target, the desk proposes a revert commit. For a customer cluster, the log says the revert bundle is held until a change window is typed.
- **Files:** Argo CD application, Argo Rollouts rollout and analysis template, and a Prometheus rule. They are illustrations and are not applied to a cluster here.
- **Limits:** the release owner is a typed name with no sign-in. Rollback-plan rules miss some phrasings, and the labelled checks show those misses.
