# Which security findings to fix now

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security team has more scanner findings than it can fix. This app ranks them by what was
actually exploited and what an attacker could reach, and drafts the reason for each choice.

No live demo is listed. Run it locally.

The systems, findings, exploit results and team figures are invented.

![A ranked list of findings with a decision for each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exposure-decision-desk/docs/main.webp)

## Try it

1. Under **Ranked exposures**, click the top row, F01. The detail shows the route to the domain controller and the score, part by part.
2. Press **Write board justification**. Without a model you get template text and the note "LLM_GATEWAY_URL is not set".
3. Press **Show a bad draft being caught**. A scripted draft is rejected for the figure 0, which is not in the evidence.
4. Click the F02 row, press **Propose acceptance**, then **Try self-approval** in the log. It is refused. Press **Approve as Security lead**, and the status reads accepted until next quarter.
5. Set **Engineer-weeks available** to 20 and leave the field. The build order under **First release cut** grows.

## What it does

| Part | What it does |
|---|---|
| Ranked exposures | 14 findings on 12 systems, marked Fix now, Schedule or Can wait |
| Finding detail | Route to a critical system, exploit test result, score parts and the justification |
| Acceptance log | Proposals to accept a risk, with who proposed and who decided |
| Does the ranking hold up? | Compares the desk and a severity-only rule with hand-written answers |
| Running the team that owns this: first 90 days | Invented delivery and on-call figures |
| First release cut | Orders a small backlog to fit 1 to 40 engineer-weeks |

## Why it is built this way

- **Proof can outrank severity.** A proven finding with a route to a critical system is marked Fix now, so a 5.3 sits above a 9.8 that was blocked. The limit: a proven finding with no such route is ranked by score.
- **Code decides the verdict.** Rules in `engine.py` set it, and a model reply does not change it. The limit: the text itself may still argue the wrong way, for example "This is harmless and needs nothing."
- **Some bad drafts are held back.** On the F01 finding, a draft with the figure 500, the id F99 or a listed word such as "mitigated" is rejected. The limit: "100,100", "F100" or a figure written in words can pass.
- **Approving under your own name is refused.** An approver name equal to the proposer's, once both are trimmed and lowercased, is refused. A proven finding cannot be proposed. The limit: there is no sign-in, so one person can type two names, even a blank one.
- **A repeated record is ignored.** Ingest keeps the first row for each key. The limit: a corrected row with the same key is dropped too.

![A scripted draft rejected, with the template text shown instead](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exposure-decision-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[api.py: FastAPI]
  A --> E[engine.py: rules, routes, checks]
  D[data.py: invented feeds] --> E
  E --> S[(SQLite in memory)]
  A --> T[team.py: team figures]
  A --> G[gateway.py]
  G -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | SQLite in memory for findings; proposals and team figures in Python |
| Tests | pytest |
| Container | A Dockerfile that runs the server |

## Run it

Needs Python 3.11 or newer. Run from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn exposuredesk.api:app --port 8080
```

## Technical details

- **Score:** twice the severity, rounded, plus exploit likelihood, proof, reach and business weight, capped from 0 to 100. A proven exploit adds 30 and a blocked one takes away 20. A proven finding with a route to a critical system is Fix now. Otherwise 70 or more is Fix now, 35 to 69 is Schedule and lower is Can wait.
- **Routes:** a recursive SQL query looks for the shortest path, of at most five hops, to a critical system.
- **Check of the ranking:** 14 hand-written answers. The release check needs no urgent item missed and 80% or better in each class. It shows nothing about accuracy elsewhere.
- **Model:** set `LLM_GATEWAY_URL` to a gateway that answers in the chat completions shape. The app sends no key or model name. With no gateway set, or when the gateway refuses the connection or returns an HTTP error, the template is shown. A malformed address or reply can make the request fail.
- **What the model receives:** the finding title, system, service, exploit evidence, a line on onward routes, decision and any scanner note. For a system that is itself critical, that line reports no onward route. The first forwarded address, or the caller's own, goes along in a header.
- **State:** proposals are shared by all visitors, capped at 200, and lost on restart.
- **Not included:** real scanner feeds, a sign-in, or an expiry for accepted risks.
