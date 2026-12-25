# Queue incident root cause desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://queue-incident-root-cause-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security training service sends campaigns and reminders through message queues. When emails
arrive late, arrive twice or lose their results, the engineer on call needs to know which part
failed. This app works that out for three incidents and replays the same traffic against a fix.

**Live demo: [queue-incident-root-cause-desk-demo.tanglement.dev](https://queue-incident-root-cause-desk-demo.tanglement.dev)**

All data is invented.

![A duplicate reminder incident with its root cause and the queue chain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/queue-incident-root-cause-desk/docs/main.webp)

## Try it

1. Press **Learners get the same reminder twice**. The root cause at minute 15 is a visibility timeout shorter than one batch, with 6,000 duplicate sends.
2. Press **Use proposed fix**. The Terraform change sets the visibility timeout to 408 seconds and the function timeout to 68, and duplicates drop to 0.
3. Press **Back to incident settings**, type 360 in **Visibility timeout (s)** and press **Replay traffic**. That one change also survives the traffic.
4. Read **DataDog monitors**. The batch time monitor would page at minute 15, 26 minutes before the first customer ticket.
5. Press **Click results are missing from reports**. Now the cause is DynamoDB write capacity, with 115,588 messages dead-lettered. **Use proposed fix** brings that to 0.

## What it does

| Part | What it does |
|---|---|
| Incident buttons | Pick one of three tickets and see the pipeline, with the failing part in red |
| Root cause | The problems it names, earliest first, each with its evidence |
| Age of the oldest message | A chart of the incident and of your settings |
| Terraform change | Old and new values, marked with minus and plus |
| Try a change | Six settings to edit, with a before and after table |
| DataDog monitors | The minute each monitor would page |
| Status update for stakeholders | A short written summary of impact, cause and the replay |

## Why it is built this way

- **The cause comes from the signals.** The app simulates the hour minute by minute and names the earliest problem it sees. Limit: low concurrency is named only when no other problem appears.
- **A fix must survive the same traffic.** It passes if the oldest message is at most five minutes old at each simulated minute end, with zero duplicates and dead letters after rounding. Limit: the judge is the same simplified model.
- **Monitors are tried against the incident.** Each shows the first simulated minute it would page, or says it does not fire. Limit: it does not copy DataDog's five minute evaluation windows.
- **Settings are Terraform variables.** A test fails if a setting has no variable in `infra/`, or a monitor name or metric is missing there. Limit: the test does not compare thresholds.

![The proposed fix replayed against the same traffic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/queue-incident-root-cause-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  A --> I[Three incidents]
  A --> S[Queue chain simulator]
  S --> F[Findings and root cause]
  S --> M[Monitor timing]
  F --> U[Status update]
  A --> T[Terraform settings diff]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Input checks | Pydantic ranges on each setting |
| Page | One HTML file with a script and an SVG chart |
| Infrastructure files | Terraform for AWS and DataDog |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn rootcause.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**The simulator.** `src/rootcause/sim.py` steps a queue, a function and a table for an hour. It is a simplified model, not AWS: no cold starts, no table burst capacity or autoscaling.

**The proposed fix.** Where a setting is below the incident's worst traffic plus a margin, it raises it. The visibility timeout is at least six times the function timeout.

**Infrastructure.** `infra/` declares the topic, both queues, the function, the table, its permissions and four monitors. The function package is an input, and this app does not apply the Terraform.

**Data and privacy.** The three incidents are written in `src/rootcause/incidents.py`. Replays are calculated on request and not stored.

**Tests.** They check that each incident fails for its stated cause, that the proposed fix holds, that a monitor pages before the ticket and that message counts balance.

**Not included.** Connections to AWS or DataDog, sign-in, saved history, and incidents of your own.
