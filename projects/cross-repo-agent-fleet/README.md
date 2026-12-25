# One change across four repositories

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-repo-agent-fleet-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A team that ships one product from several code repositories has to change all of them
together. This app splits one change (a new lot number field on orders) into parts, runs
them in parallel, checks the result, and only then accepts it.

**Live demo: [cross-repo-agent-fleet-demo.tanglement.ai](https://cross-repo-agent-fleet-demo.tanglement.ai)**

All companies, orders and code in the demo are invented. The agents are scripted: no AI
model is called.

![A fleet run with its review findings and the checks on the merged code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-repo-agent-fleet/docs/main.webp)

## Try it

1. Press **Run the fleet**. Four agents work on their own branches. The first review round shows three mistakes, the second shows none, and the verdict reads "MERGED".
2. Press **Run with the reviewers off**. Each repository's own check passes, but the verdict reads "HELD" and main is left as it was.
3. Press **Split it badly (two tasks, one file)**. The run is refused before any agent starts.
4. Press **Split badly and fan out anyway**. Git reports a real merge conflict and the conflict markers are shown.
5. Press **Provision eu-west for one tenant**, then **Leak across tenants**. The first ends "LIVE", the second "HELD BACK" at the isolation step.

## What it does

- **The change:** shows the request and what each of the four agents has to do.
- **Direct the fleet:** runs the agents, the reviewers, the merge and the checks, and shows a timeline, each branch and each diff.
- **Stand up an environment:** copies one tenant's orders into a second region, then reads the result back.

## Why it is built this way

- **Overlapping tasks are refused up front.** Each task lists the files it owns, and two tasks in one repository that share a file stop the run before any agent starts. It compares the declared lists, not what an agent writes, and the fan out anyway button skips the refusal.
- **Green repository checks are not enough.** In the first pass each repository's own check passes although three mistakes are in the code: a query that crosses tenants, a column that cannot be null, and a web type that says a lot number is always there. Three reviewers, which are Python functions that read the files, find them. Each checks a fixed list of things in named files.
- **Merged code is tested across repositories.** Four probes run the database, API, SDK and web type together. With reviewers off they still catch the query and the column. They miss the web type: with that mistake alone and no review, the change merges.
- **Main moves last.** Task branches first merge into an `integration` branch, and `main` is fast-forwarded after the checks and probes pass. The four repositories move one after another, so a git failure in the middle would leave them out of step.
- **A step counts when its read-back matches.** After the source data is loaded, each region step compares what it expected with what it read. The regions are two local database files, not a cloud.

![A run that was held back by the checks on the merged code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-repo-agent-fleet/docs/after.webp)

A finding names the task that owns the file, and only that task runs again. The agents get
at most two rounds of rework.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Run engine]
  E --> W[Scripted agents in git worktrees]
  W --> R[Three reviewers]
  W -->|reviewers off| I
  R -->|findings| W
  R --> I[integration branch]
  I --> G[Repository checks and cross-repo probes]
  G -->|all pass| M[main]
  A --> P[Region setup in two SQLite files]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML page with an inline script |
| Version control | Git, run as a subprocess in temporary folders |
| Region data | SQLite |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and a recent Git, installed in `/usr/local/bin`, `/usr/bin`
or `/bin`.

```bash
cd projects/cross-repo-agent-fleet
pip install -e ".[dev]"
pytest -q
uvicorn fleet.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **The demo repositories:** an SDK, an API, a web app and one Terraform file. They are created fresh for each run and deleted after it. Nothing is deployed, and Terraform is never run.
- **Git setup:** commits use a fixed identity and ignore the machine's global and system Git config.
- **Privacy:** there are no accounts or sign-in. The last 20 run records stay in memory, and a visitor can read one by its number at `/api/fleet/runs/{rid}`.
- **Limits:** at most two fleet runs at a time; a third gets HTTP 429. Restarting the server clears the records.
- **Tenant scoping:** SQLite has no row-level security, so the isolation step tests a condition in one read function.
- **Tests:** `tests/test_fleet.py` covers the seeded mistakes, the parallel runs, the held, refused and conflict outcomes, both environment faults and the input checks.
- **Not included:** model calls, real cloud resources, and a change of your own choosing.
