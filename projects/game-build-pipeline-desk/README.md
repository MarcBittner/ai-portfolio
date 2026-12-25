# Game build pipeline desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://game-build-pipeline-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A game studio builds its games for consoles, computers and phones. A build that fails hours
in can cost a night. This app ranks the failures by hours lost, lets you add an early check for
each cause, and shows whether tonight's builds finish before the team starts work.

**Live demo: [game-build-pipeline-desk-demo.tanglement.dev](https://game-build-pipeline-desk-demo.tanglement.dev)**

The games, partners, times and costs are invented. No real build is run.

![Build failures ranked by the hours they cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-build-pipeline-desk/docs/main.webp)

## Try it

1. Read **1. What is costing the most build time (last 14 days)**. The first row is the console SDK version mismatch. Press **Add check before full build** on it. The button changes to **Check added**.
2. Under **2. Submit a change**, choose **Game** Ember Vault and **Break it with** Console SDK version mismatch. Press **Run the pipeline**. PS5, Xbox and Switch stop at Validate after 4 minutes. Windows passes.
3. Under **3. Tonight's full rebuild (starts 20:00, needed by 07:00)**, the last build finishes at 08:37, too late. Tick **Shared asset cache**: it finishes at 03:46 for $210 more a month. Untick it and set **Windows build agents** to 6: it finishes at 05:19.
4. Press **Draft postmortem** on the first row to see the impact, latest occurrences and action.
5. Under **Latest builds and artifacts**, press **Home studio** on a passed build. The button now says it was sent.

Visitors share one copy of the data. **Reset the data** restores it.

## What it does

| Part of the page | What it does |
|---|---|
| Build time lost | Failure causes ranked by hours, with owner and fix |
| Submit a change | Simulates the pipeline stages for the chosen platforms |
| Full rebuild | A timeline of jobs on agents, with finish time and monthly cost |
| Platform health | Builds, success rate and average good build for each platform |
| Latest builds | Artifact path, size and hash, and sending to a site |
| Jenkinsfile | The pipeline as text, including the checks you added |

## Why it is built this way

- **Failures are ranked by build hours lost, rounded to a tenth, not by count.** On one platform, the later a build fails, the more time it has used. The limit: the hours are the stage times written in the code, not measurements.
- **A cause is read from the log line by a text pattern.** A person can read the pattern and argue with it. The limit: the app writes these logs itself, so the patterns have not met a real one.
- **An added check stops that fault at Validate until the data is reset.** The point is to stop paying for the same late failure twice. The limit: the check is not run; the simulation fails the build at Validate.
- **The night plan gives each job to the agent of its kind that is free first.** iOS jobs go to Mac agents and the rest to Windows agents. The limit: jobs are taken in a fixed order, so it may not be the best possible plan.
- **A failed build has no artifact to send.** The page shows no send button for it, and the server refuses the request. The limit: sending only records the site name; no file moves.

![The night rebuild on build agents, with the deadline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-build-pipeline-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Pipeline and triage in memory]
  A --> S[Night schedule]
  C[Invented titles, stages and causes] --> P
  C --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| State | In memory, no database |
| Page | HTML, CSS and JavaScript with no framework |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn buildpipe.api:app --port 8080
```

Then open port 8080 on your own computer.

## Technical details

- **Privacy:** there is no sign-in. Anyone who can reach the app can add checks, send builds or reset the data.
- **Data:** the history is generated from a fixed seed. It resets on restart, and also when a new run finds more than 400 stored builds, generated ones included. A reset removes added checks.
- **Night plan:** a full rebuild counts three times the cooking of a single change. With the cache, one platform of each game cooks in full.
- **Tests:** they cover log classification, the early check, the ranking, sending artifacts, refused input and the night plan.
- **Not included:** a game engine, version control, console tools or stored files. The Jenkinsfile is shown, not run.
