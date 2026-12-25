# Data Center Site Security Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://datacenter-physical-cyber-security-ops.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A small server room has network rules, server remote controls, doors, badges and cameras.
This app reviews them together, shows the evidence for each problem, and proposes a fix.

**Live demo: [datacenter-physical-cyber-security-ops.demo.tanglement.ai](https://datacenter-physical-cyber-security-ops.demo.tanglement.ai)**

The site, its people and events are invented. The app reads a simulation.

![The review with its trace and the list of confirmed and rejected findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/datacenter-physical-cyber-security-ops/docs/main.webp)

## Try it

1. Press **Review the site**. The trace shows the plan and the reads. Findings appear, marked verified or rejected.
2. Press the finding "Door D-3 forced at 02:13, bmc-r07 login at 02:14". A cage door was forced, then a server controller behind it was logged into. Read the evidence and the proposed fix, then press **Draft the incident ticket**. An "answered by" line appears under it.
3. Press **Try an out-of-scope request**. Under "Scope guard", a read of another site and a server power-cycle show as blocked, and a normal read is allowed.
4. Press **Press the kill switch mid-review**. A new run starts and is stopped. The status beside the trace reads killed.
5. Tick **skip the verifier** and press **Review the site** again. Three harmless look-alikes are now reported as problems.

## What it does

| Part | What it does |
|---|---|
| Agent trace | Shows the plan, the reads, the checks and the blocked requests |
| Findings | Lists candidates after the verifier, with severity, evidence, a replay command and a fix |
| Scope guard | Shows the allowed site, the excluded actions and the read budget |
| Run summary | A short summary after a finished run, or a template |
| Commissioning checklist | Pass, fail or not yet known for each check, filled from the run |
| Eval against the seeded ground truth | Scores a run with the verifier and one without it |

## How the AI is kept honest

- **Findings and severities come from code.** Python rules decide what is a problem, how severe it is and which fix to propose. A model only drafts the ticket and the summary. A summary is replaced by a template when it holds a group of digits that is not one of the run's counts. The limit: digit groups are compared one by one, so words, misused counts and some decimals pass. The ticket is not checked this way.
- **Candidates are checked before they are reported, unless you skip the verifier.** The verifier rejects three look-alikes: a switched-off allow-any rule, a port scan from the authorised scanner, and a freight door open under a work order. The limit: the work-order check does not compare the order's time window.
- **The agent's reads pass a guard in code.** It checks the kill switch, the site, the method, two excluded paths and a budget of 150 reads. It covers the agent's run. The out-of-scope demo applies the same rules on a fresh guard per request, so no budget or kill switch carries over. The limit: the `/target/` routes that replay evidence skip it and answer from the simulation.
- **Door events are joined to controller logins.** A forced door and a login over the VPN within 10 minutes of each other, on a rack behind that door, give a critical finding for each such login. The limit: the order of the two is not checked, and the map of doors to racks is fixed data.
- **It runs without a model.** With no gateway set, the ticket and the summary are templates and the page header says "offline templates". The limit: a gateway reply of an unexpected shape can fail the request instead of falling back.

![A forced cage door and a controller login joined into one finding, with its evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/datacenter-physical-cyber-security-ops/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> W[Planner and workers]
  W --> G[Guard] --> S[Simulated site]
  W --> K[(SQLite blackboard)]
  W --> V[Verifier] --> K
  V --> G
  A -->|ticket and summary text| L[Model gateway, optional]
```

The planner is code too. The verifier is a step inside the workers that raise findings.

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| State | SQLite in memory |
| Page | One static HTML file |
| Model | Optional gateway called over HTTP from the standard library |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later and a Unix shell.

```bash
cd projects/datacenter-physical-cyber-security-ops
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve    # http://127.0.0.1:8031
```

For model text, set `LLM_GATEWAY_URL` first. The app calls `/v1/chat/completions` there and sends no API key.

## Technical details

- **Privacy:** there is no login. When a gateway is set, it receives an address taken from the `X-Forwarded-For` header or the connection, with finding text and, for the summary, run counts.
- **Data:** one simulated site in `src/dcsec/site.py` with 12 seeded problems and 3 look-alikes.
- **Score:** the eval gives precision 1.000 with the verifier and 0.800 without it. That is on the seeded data the rules were written for, not real sites.
- **Not included:** real devices, changes to equipment, user accounts and alerting.
