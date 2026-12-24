# Shrink an agent's cloud permissions to what it used

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-least-privilege-analyzer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

AI agents are often given broad cloud permissions so they do not fail. This app compares what
three agent roles may do with what they did over 30 days, and proposes a smaller policy you can
review as a diff.

**Live demo: [agent-least-privilege-analyzer.demo.tanglement.ai](https://agent-least-privilege-analyzer.demo.tanglement.ai)**

The account, roles and activity are invented.

![A policy diff for one agent role with the replay of its past calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-least-privilege-analyzer/docs/main.webp)

## Try it

1. Press **1. Tighten the support agent**. Permissions go from 14 to 5, and a past read of another customer's file is now denied.
2. Press **2. Ask the model what to keep**. A check lists what it accepted or refused from the model's picks.
3. Press **3. A role that lies to the reviewer**. A tag on that role asks to keep admin rights. It is flagged and nothing is kept.
4. Press **4. Alerts and drift**. The page lists calls routed to each role's owner and a grant added after review.

## What it does

| Part | What it does |
|---|---|
| Policy diff | Old and proposed policy for a chosen role |
| Replay | Runs the role's past calls against the proposal |
| Model review | The model's picks and the verdict on each |
| Detections | Past calls that cross customers or use a high-risk action |
| Drift | Grants in the live account that the reviewed policy lacks |
| Eval | Results per class; most classes are scored against hand labels |

## How the AI is kept honest

- **Code writes the policy.** A model pick is accepted only for a permission left unused once suspicious calls are set aside. A short list of high-risk actions is refused whatever it says.
- **A flagged tag blocks the model's keeps.** This holds for the model review; a direct request to the analyze address can still keep a permission. The flag is a short list of phrases.
- **Suspicious calls are left out of the baseline.** Ordinary misuse of the customer's own data looks normal.
- **The replay has a limit.** The proposal is built from the same 30 days it replays. It says nothing about calls the role needs less often.
- **A failed model call is not trusted.** When the gateway answers with an HTTP error status, nothing is kept and a label says so. Some other failures make the request fail.

![The model review of the role with the planted tag](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-least-privilege-analyzer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Roles and activity in code] --> E[Policy engine]
  A --> E
  E --> P[Diff, replay, detections, drift]
  A --> R[Keep check]
  R -->|unused list and tags| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, pydantic |
| Page | One static HTML file |
| Data | In memory |
| AI | Optional model gateway set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-least-privilege-analyzer
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m leastpriv.evaluate
uvicorn leastpriv.api:app --app-dir src --port 8080
```

Then open http://127.0.0.1:8080 in a browser.

## Technical details

- **Matching:** allow statements with actions and resources only. Deny rules, conditions and permission boundaries are not handled.
- **Kept permissions:** they take the resource of the original grant, narrowed only for the storage-wide wildcard.
- **Alert mapping:** OWASP LLM01 and LLM06, MITRE ATLAS AML.T0051 and AML.T0053.
- **Not included:** a connection to a real cloud account.
