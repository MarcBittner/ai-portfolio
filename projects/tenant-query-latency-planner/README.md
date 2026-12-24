# Tenant query latency planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-query-latency-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Several customers share one set of query workers. When one of them floods it, everyone else
waits. This app looks for a change that brings the slow queries back within target, or says who
still misses. It waits for a person to approve.

**Live demo: [tenant-query-latency-planner.demo.tanglement.ai](https://tenant-query-latency-planner.demo.tanglement.ai)**

The traffic is invented, and nothing is applied to a real system.

![A plan for the shared pool with each tenant's latency](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-query-latency-planner/docs/main.webp)

## Try it

1. Press **Quiet Tuesday**. Each tenant is inside target, so the plan keeps the shared pool.
2. Press **An AI agent fans out**. The plan gives each tenant its own workers and caps the agent at 7.5 queries per second.
3. Press **Verify by simulation**. A table puts predicted and simulated latency side by side.
4. Press **Region failover: half the capacity**. The plan says it cannot meet each target. Under **3. Approval and audit**, press **Approve**. It is refused.
5. Type a reason of at least 15 characters, press **Approve**, then **Apply (simulated)**.

## Screens

| Screen | What it does |
|---|---|
| 1. Plan | Six sample cases, your own JSON, the latency table and rejected options |
| 2. Change artefacts | A pool config and an infrastructure change, as text |
| 3. Approval and audit | Approve, apply and a hash-chained list of actions |
| Eval | Scores the planner on 120 generated tenant mixes |

## How the AI is kept honest

- **Code picks the plan.** Queueing formulas and a fixed list of options decide it. A model only words the change request. The limit: the model text can be wrong about what the plan does.
- **Shown model text has no new digits.** The limit: digit groups are compared, so numbers in words or a wrong claim can pass.
- **Capping traffic comes late.** The planner tries the shared pool, quotas and more workers before a cap. The limit: it takes the first option that works, not a proven cheapest one.
- **A plan that misses targets needs a reason.** Approval then asks for at least 15 characters. The limit: the text is not read, and the approver name is free text.
- **A simulator checks the formulas.** It is a separate piece of code. The limit: simulated latency can be higher than predicted. In the eval the lowest ratio of predicted to simulated was 0.56.

![A plan that cannot meet every target](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-query-latency-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Planner and queueing formulas]
  A --> S[Simulator]
  A --> R[Config and change text]
  A -->|optional| G[Model gateway]
  A --> M[Sessions in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| AI | Optional chat gateway, set by `LLM_GATEWAY_URL` |
| Storage | In memory, no database |
| Tests | pytest and a simulated eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/tenant-query-latency-planner
pip install -e ".[dev]"
pytest -q
python -m tqlp.evaluate
uvicorn tqlp.api:app --port 8040
```

Then open http://localhost:8040. The evaluate command rewrites `eval-report.md`.

## Technical details

- **Targets:** 99% of queries within 2500 ms for gold, 4000 ms for silver and 9000 ms for bronze.
- **Model of load:** steady random arrivals and service times. It has no query priorities and no cache effects.
- **Burst cap:** it rejects real queries.
- **Degraded plans:** higher tiers get workers first. Within one tier the order is by name, so in the failover case the flooding agent is served and another bronze tenant misses.
- **Your own case:** 1 to 8 tenants and at most 200 workers.
- **Sessions:** 200 are kept in memory. A new plan starts a new audit list.
- **Privacy:** no sign-in. With a gateway set, plan figures, names of tenants over target or capped, and the visitor's network address are sent to it.
- **Known fault:** a gateway reply with null text or an empty choices list ends in a server error.
- **Not included:** any real cluster, infrastructure run or live traffic.
