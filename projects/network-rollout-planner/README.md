# Plan a private network rollout and test who can reach what

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://network-rollout-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Setting up a private network for a new customer fails in quiet ways: a mistyped port, a route
nobody approved, a rule that lets too many people in. This app turns requirements into an
access policy and router commands, then tests who can reach what on a model of the network.

**Live demo: [network-rollout-planner.demo.tanglement.ai](https://network-rollout-planner.demo.tanglement.ai)**

The three customers, their networks and their call notes are invented.

![A generated plan with its simulated checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-rollout-planner/docs/main.webp)

## Try it

1. Press **Analyze** on the first customer. The requirements appear as a table, each tied to a call note, with open risks below.
2. Under What changes for whom, press **Explain** on one card. A sentence appears, labelled with where it came from.
3. Press **Generate plan**. The policy and router commands appear, and the badge reads READY with 9 of 9 checks passing.
4. Open **Broken setup**, choose the third customer and press **Diagnose and fix**. It goes from 0 of 6 checks passing to 6 of 6 in two rounds. The second round finds two networks that share address space.
5. Open **Eval** and press **Run eval**.

## Screens

| Screen | What it does |
|---|---|
| Engagement | Call notes, editable requirement lines, risks and a model reading of the notes |
| Plan | The generated policy, router commands, simulated checks and reusable patterns |
| Broken setup | Traces failing checks to causes, applies fixes and runs the checks again |
| Probe | Asks whether one device can reach a host or device on a port |
| Reusable assets | Lists the patterns and the snippet for each |
| Eval | Injects faults into the plans and checks the cause found |

## How the AI is kept honest

- **Code decides and the model explains.** Code gives each verdict. A model explanation is dropped if it has digits that are not in the facts. Its wording is not checked.
- **The model's reading of a note is only compared.** The page shows whether its pick matches the requirement line. The pick does not change the plan.
- **READY means the checks passed.** Each line is tested from at most two devices to at most two devices. A deny line that names an unknown group gets no check.
- **A fix is run again before it counts.** Checks are built again and run on the fixed setup. This proves it on the model, not on a real network.
- **Planned router commands are narrow.** The planned router commands advertise the /24 ranges that hold a required host. The repair of a broken setup can leave a wider auto-approval in the policy.

![The broken setup with its causes and the fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/network-rollout-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI service]
  A --> P[Planner]
  P --> S[Network simulator]
  A --> D[Diagnose and fix]
  D --> S
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional, through a gateway address in `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/network-rollout-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m rollout.evaluate
uvicorn rollout.api:app --port 8040
```

Then open http://127.0.0.1:8040. The evaluate command rewrites `eval-report.md`.

## Technical details

- **Policy:** groups, tag owners, host names, accept rules and route auto-approval. Anything not accepted is denied.
- **Requirements:** up to 40 lines of the form allow or deny, a source, a destination and ports, listed one by one.
- **Commands:** router setup for AWS, GCP, Azure and on-premises, in which `meshctl` is a made-up tool name. They are printed, not run.
- **Eval:** 22 cases, 21 with an injected fault and one as found, each checked for the right cause and a fix that passes.
- **Not included:** a real network, saved work and sign-in.
