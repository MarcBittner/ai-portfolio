# Phone server restart check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phone-server-restart-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-222?logo=javascript)](https://developer.mozilla.org/docs/Web/JavaScript)

Servers that carry phone calls need restarts, and people keep calling while you do it. This page takes a restart plan
and says whether callers will still find a free line, hour by hour. If not, it says when, where and how many.

**Live demo: [phone-server-restart-check.demo.tanglement.ai](https://phone-server-restart-check.demo.tanglement.ai)**

The servers, places and calls are invented. The price of a rented server is a public list price.

![A restart plan with its verdict and the hour by hour table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phone-server-restart-check/docs/screenshot.png)

## Try it

1. Leave **Restart how many at once** on 8 servers and **Start at** on Thu 20:00. Press **Check this plan**. It is **Refused**: in the hour from Thu 20:00, about 423 calls at the East data center would find no free line.
2. Change **Start at** to Thu 21:00. It turns **Safe**, and all 24 servers are restarted by Thu 23:56.
3. Tick **Also plan for losing any one data center during the work**. It is **Refused** again: if East fails, Central runs short.
4. Tick **Rent up to 12 extra cloud servers for the night**. It is **Safe**, with up to 2 rented servers, 3 server hours, $1.01.

**Take the 4-step tour** walks the same path. **Start over** brings back the first view.

## What it does

| Part | What it does |
|---|---|
| Plan form | How many at once, start hour, a failed data center, rented servers |
| Verdict | Safe with the end time and rental cost, or Refused with the first short hour |
| Hour by hour | Lines needed and lines up at each place, red where too few |
| Which servers go when | Each group, its start and end, and how long emptying takes |
| The week of calls | Calls in each of 168 hours, with the planned work marked |

## Why it is built this way

- **Lines come from the standard formula.** `erlang.py` computes Erlang B, and tests compare it with a [published table](https://www.montana.edu/aolson/ee447/erlang-table.pdf). Wikipedia [explains it](https://en.wikipedia.org/wiki/Erlang_(unit)#Erlang_B_formula).
- **No running call is cut.** A server stops taking new calls first. It restarts after the last call has ended, with 99 % certainty. Longer calls mean a longer wait.
- **Safe has one meaning.** In every hour and at every place, at most 1 new call in 1,000 finds no free line.
- **A lost building is checked, not assumed.** With the box ticked, each of the three data centers is failed in turn and its calls go to the other places.
- **Rented servers are limited.** Calls that do not fit move to the cloud region, which can grow by 12 servers. Beyond that the plan is still refused.

![The hour by hour table with places that run short](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phone-server-restart-check/docs/detail.png)

## Who runs it this way

- Kubernetes, software that runs services on groups of machines, has a [disruption budget](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/). It refuses to empty a machine if too few copies of a service would stay up. Here the budget is free lines.
- [NIST SP 800-40 Rev. 4](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-40r4.pdf), a public US guide to patching, names restarting as a step that can make a patch take effect, and advises rolling patches out in phases.

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|plan| A[FastAPI: api.py]
  A --> P[plan.py: groups, hours, failures, renting]
  P --> E[erlang.py: Erlang B]
  P --> F[fleet.py: made-up fleet, calls, price]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | Constants in `fleet.py`, no database |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/phone-server-restart-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m restartcheck
```

Then open http://localhost:8080. The API reference is at `/docs`.

## Technical details

- **Privacy:** the server stores nothing. Each check is worked out from the request, so visitors do not affect each other.
- **Limits:** 1 to 24 servers at once and 24 start hours. Nothing is restarted.
- **Price:** $0.338 per hour for an [Azure F8s v2 Linux server in East US](https://prices.azure.com/api/retail/prices?$filter=armRegionName%20eq%20%27eastus%27%20and%20armSkuName%20eq%20%27Standard_F8s_v2%27%20and%20priceType%20eq%20%27Consumption%27), read 2026-12-31. Traffic and licences are left out.
- **Tests:** the formula against the table, the drain time, the refusal, the recovery and bad input.
- **Assumptions:** 240 calls per server, 10 minutes to restart, call lengths of 3 to 6 minutes on average, calls arriving at random. The full call rate of the hour applies to the servers still taking calls.
- **Left out:** real restarts, tickets, budgets, staff rotas and any language model.
- **Main choice:** each place must carry its own calls, so the answer can name a place. One shared pool was not chosen, as it hides where the shortage is.
- **At ten times the size:** the formula stays cheap. Fleet and calls would come from monitoring, and groups would be planned per place.
- **Legal:** there is no personal data. A real call service has duties on call records and emergency calls, which this demo does not cover.
