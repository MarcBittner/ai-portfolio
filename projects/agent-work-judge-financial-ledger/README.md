# A judge for agent-written financial code

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-work-judge-financial-ledger-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Code that builds a profit and loss report can look right and still be off by a cent or mix
two companies' figures. This app runs a proposed change against known results and
reports a verdict, such as approved, rejected or blocked.

**Live demo: [agent-work-judge-financial-ledger-demo.tanglement.ai](https://agent-work-judge-financial-ledger-demo.tanglement.ai)**

All companies and figures are invented. The agent's attempts are written in advance; no model runs.

![An agent attempt rejected with the cells that differ](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-work-judge-financial-ledger/docs/main.webp)

## Try it

1. Press **Small clean change**. The attempt is approved, with each check listed.
2. Press **Rounding drift, then recovery**. The float version is rejected with the cells that are a cent off. The second attempt is approved.
3. Press **Tenant leak: stopped, security paged**. It is blocked at once, with no retry.
4. Press **Load a float version**, then **Judge it**. Your box is judged the same way. You can also edit the code.
5. Press **Reset**, **Ingest batch 1**, **Replay batch 1**, then **Reconcile**. The replay adds nothing, and the totals match a full recompute.

## What it does

| Part | What it does |
|---|---|
| Harness | Shows each attempt, its tool calls as allowed, held or denied, and the outcome |
| Judge it | Runs your own function through the same checks |
| Checks | Functional cases, results to the cent, code shape, security and speed |
| Ledger service | Takes entries in batches and keeps monthly totals for each company |

## Why it is built this way

- **The verdict comes from rules and data.** Results are compared with a separate `Decimal` calculation. Limit: it is only as right as that reference and its cases.
- **A static filter runs before the code does.** In code that parses, a plain import outside the list or a directly named banned call is blocked. Limit: the filter can be bypassed. It catches honest mistakes and is not a sandbox.
- **A security failure is not retried.** A blocked attempt ends the run and goes to on-call. Limit: other failures go back to the agent, up to three attempts.
- **A protected file waits for a person.** A write to the rounding policy is held even when the checks pass. Limit: the tool calls are a scripted list, so this shows the policy and does not guard real files.
- **Replaying a built-in batch adds nothing.** The ledger keys rows by id and rejects a changed row under a used id. Limit: entry values are not checked, and a bad amount can break reconcile until **Reset**.

![A ledger replay and reconcile](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-work-judge-financial-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  H[Scripted attempts or your code] --> S[Static checks]
  S -->|passes| P[Separate Python process]
  P --> C[Compare with reference]
  C --> V[Verdict]
  S -->|unsafe| V
  B[Entry batches] --> L[In-memory ledger]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic |
| Money | `decimal` with half-up rounding |
| Limits | `subprocess` with memory, CPU and wall-time limits |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer on Linux, for the process limits. The app is at http://127.0.0.1:8000.

```bash
cd projects/agent-work-judge-financial-ledger
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn workjudge.api:app
```

## Technical details

- **Candidate process:** `python -I`, passed no environment variables, with 512 MB of memory, 6 seconds of CPU and an 8 second timeout.
- **Imports allowed:** decimal, collections, itertools, math, typing, dataclasses, functools and operator.
- **Speed check:** a rollup of 4,000 entries is timed, and over 350 ms fails. The result depends on the machine.
- **Load:** two candidate processes run at once, and a request that waits too long is not judged. Code over 8,000 characters is not run.
- **Rough edges:** a function that prints or returns an odd shape can fail the request instead of getting a verdict.
- **Ledger:** one copy shared by all visitors.
- **Not included:** a language model, real repository access, a filesystem or network barrier around the candidate code, and sign-in.
