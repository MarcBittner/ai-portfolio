# Campaign launch fault drill

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campaign-launch-fault-drill-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

For staff engineers who own a workflow that crosses other teams' services. An ad launch asks a model for the
reward, holds the brand's budget, creates the offer and goes live. One lost reply can leave the budget held for
one reward and the offer live with another. This app plays every order of faults before anyone builds the launch.

**Live demo: [campaign-launch-fault-drill-demo.tanglement.dev](https://campaign-launch-fault-drill-demo.tanglement.dev)**

The teams, contracts and amounts are invented.

![The launch can break in 11 ways, and the first one needs a single fault](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-launch-fault-drill/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The launch can break in 11 ways, and 4 of them need only one fault. The first path shows a worker that restarts and asks the model again: Budget works with 1,500 points, Offers with 1,750.
2. Press **What closes this?** One change is enough: save the model's answer. Press **Put it in the workflow**.
3. Press **Find the changes that close all**. Nine more changes come up, with the team that has to make each one and what breaks without it.
4. Press **Put them in the workflow**. The launch holds, and **What to ask each team** has the requests, each with a drill.
5. Set **Faults allowed** to **up to 3**. It still holds.

## What it does

| Part | What it does |
|---|---|
| What can go wrong | Each broken promise once, with the fewest faults it needs |
| The path | Calls, replies, restarts and late arrivals in order, and what each team holds |
| What closes this? | The contract changes for one failure |
| What to ask each team | Requests with the drill that proves them |
| The workflow and its contracts | Edit the file or open your own, up to 8 steps |

The second sample, **Receipt reward**, has other teams and steps and goes through the same check.

## Why it is built this way

- **No answer is not a no.** After a lost reply the worker cannot know what happened. The app plays both cases, and the case where the call arrives after its own cancel. Limit: a late cancel is not played.
- **A model is not a database.** Asked twice, it can answer twice. If the answer is not saved, two services act on two decisions, and each of them did nothing wrong. Limit: the app calls no model. It plays the answers written in the file.
- **What shoppers saw is not undone.** Before the placement is live, a failed launch goes back. After it, the launch has to be finished. Limit: a refusal that never ends needs a person, and the app does not model that.
- **Other teams are asked last.** The app tries to drop each service change before each change in the worker. No change in the result can be left out, but another set of the same size may exist.
- **The search is checked by something simpler.** The tests also run an ordinary worker against ordinary services with random faults. On both samples and on half-changed contracts it must break in exactly the ways the search lists. Limit: these runs use one or two faults, not three.

![The changes that close everything, with the team that has to make each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-launch-fault-drill/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: workflow file] --> A[FastAPI]
  A --> S[spec.py: read and edit the file]
  S --> P[play.py: every order of faults]
  P --> W[words.py: path and drill]
  P --> F[fix.py: changes that close it]
  F --> S
  W --> B
  F --> B
```

## Stack

| Layer | Choice |
|---|---|
| Search and API | Python 3.11, FastAPI, Pydantic, PyYAML |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/campaign-launch-fault-drill
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn drill.main:app --port 8080
```

## Technical details

- **Faults played:** a reply is lost, a call is lost, a call arrives late, a service refuses, the worker stops before it saves, and the reply to a cancel is lost.
- **Promises checked:** nothing exists twice, nothing stays after a launch is called off, nothing is given back twice, one model answer for all, nothing live without what it needs, nothing taken back that shoppers saw.
- **The search:** cheapest first, by faults and then by steps. Equal situations are joined, so the sample needs 561 of them for two faults.
- **What a contract says:** idempotency key or not, cancel by id, by key or by amount, and whether a cancel that comes before its create is remembered.
- **Not modeled:** two launches that compete for one budget, a late cancel, a key that expires, and steps that run at the same time. The app checks the design and not the code of the services.
- **Privacy:** the server keeps no file. The browser stores the text and unchecked edits and sends the text with each request, so visitors share nothing.
- **Limits:** 8 steps, 20,000 characters, 3 faults, 150,000 situations. A search stops after 6 processor seconds. The search for changes, with all its searches, stops after 15.
