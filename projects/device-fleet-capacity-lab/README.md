# Device fleet capacity lab

[![Live demo](https://img.shields.io/badge/live_demo-offline-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/device-fleet-capacity-lab)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Whoever runs a cloud of test phones needs to know how much more traffic it can take, and when
to order more machines. This app simulates iOS simulators, Android emulators and Mac build
runners under load, shows which group breaks first, and says when hosts must be ordered.

**Live demo: [none running at present, use the code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/device-fleet-capacity-lab)**

The fleet, the prices and the traffic are invented.

![Load test of the default plan during a partner launch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-fleet-capacity-lab/docs/main.webp)

## Try it

Start it with the commands under Run it, then open http://localhost:8133.

1. The page opens with **Partner launch** selected and already run on the default plan. All three pools show "misses target": the target is 95% of sessions waiting 30 seconds or less, and at most 1% rejected or timed out.
2. In the plan fields, set ios hosts to 16, android hosts to 20 and build hosts to 40, then press **Run load test**. Every pool meets the target, and the fleet cost reads $73.6 an hour.
3. Open **Capacity model** and drag **Monthly demand growth**. The table shows how many months until each pool breaks, if within 3 years, and when to order. At 25% two pools are marked "late".
4. Open **Planner (model)** and press **Propose a plan** with **Offline** chosen. You see the default plan, not your edits, and the cheapest passing plan the code search found.
5. Press **Write the memo**. Three lines appear, each tagged with the finding it cites, and the page says whether the check passed.

## Screens

| Screen | What it does |
|---|---|
| Load test | Pick a steady day, partner launch, growth or host loss, edit the plan, and see waits, rejections, queue charts and cost per hour |
| Capacity model | Months until each pool breaks, order dates, and the formula compared with the simulator |
| Planner | A proposed fleet plan and a short memo, from code or from a model |

## How the AI is kept honest

- **A model's plan is graded by the simulator.** A plan value outside its fixed range rejects the reply; otherwise the simulator runs it next to the default plan. Limit: a key the model leaves out or misspells takes the default value.
- **A model memo is checked against the findings.** A line with no finding tag, or an unknown one, rejects the memo, and the code memo is shown. Digits are compared with the tagged findings too. Limit: some wrong numbers pass, and so does a right number used for the wrong thing.
- **Two methods size the fleet.** A queueing formula (Erlang C) and the simulator each count the hosts needed. In the six rows shown, steady and doubled load, the simulator needs the same number or one more. Limit: the launch and host loss scenarios are not compared.
- **The page works without a model.** The plan then comes from a code search and the memo from code. If the gateway cannot be reached or answers with a server error, the page says so and shows the code answer. Limit: some other faults still fail the request.

![A memo with its finding tags and the result of the check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-fleet-capacity-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Simulator]
  A --> C[Erlang C, plan search, findings]
  A -.optional.-> G[Model gateway]
  G -.plan and memo.-> A
  A --> V[Range check and memo check]
  V --> S
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI with Pydantic, run by Uvicorn |
| Page | One HTML file with its script inline |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/device-fleet-capacity-lab
./run.sh setup
./run.sh test
./run.sh eval
PYTHON=.venv/bin/python ./run.sh serve
```

To use a model, set `LLM_GATEWAY_URL` to a gateway that takes chat requests with no key and no model name. Without it, that choice is off.

## Technical details

- **Simulator:** sessions arrive over 90 simulated minutes, one independent pool per device type. A request takes a booted slot, else boots a cold one, else waits in a queue of up to 40 by default. A queued request that has waited over 120 seconds is counted as timed out when its turn comes.
- **Randomness:** the seed is fixed, so the same plan and scenario give the same result.
- **Order dates:** the month a pool breaks minus the host lead time, 8 weeks for Mac hosts and 1 week for cloud VMs.
- **Privacy:** no database and no accounts. With a gateway set, a model call sends your IP address, taken from `X-Forwarded-For` or the connection, as a visitor id, along with simulator results or findings.
- **API:** the page calls `/api/config`, `/api/simulate`, `/api/capacity`, `/api/propose` and `/api/memo`.
- **Tests:** they cover the simulator, the formula, the memo check and the API with a stand-in gateway. The eval command in `run.sh` fails if no passing plan is found or the memo check breaks.
- **Not included:** network, storage, a control plane, or failures beyond host loss.
