# Parallel agent merge desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://parallel-agent-merge-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Several coding agents work side by side, and each one reports its work as done and tested. Put
together, the work breaks: a customer pays another price than the one shown. This app merges the
branches in each combination, finds which ones clash, and says what can ship today and what goes back.

**Live demo: [parallel-agent-merge-desk-demo.tanglement.dev](https://parallel-agent-merge-desk-demo.tanglement.dev)**

The online clinic, its code and its patients are invented.

![Eight agent branches as tracks into main: four merge today, four are held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parallel-agent-merge-desk/docs/screenshot.png)

## Try it

1. Read the top: all 8 branches are green alone, and merged together 4 checks go red. The first one is open: 116 of 200 visitors pay another price than they saw.
2. Press **Send back to its agent**. The answer is refused: it mends the price, but 112 of 200 patients now see another price on their second device.
3. Press **Send back with the reason**. The second answer passes, and 5 branches can go instead of 4.
4. Tick **Must go today** for "Pause a plan" and for "Ship refills three days early". No set holds both, because a paused patient would still be sent medication.
5. Untick one. In the last row, "Retry a renewal after a timeout", press **Show it**. Its check also passes without the change. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Merge decision | The branches, what goes wrong in which combination, the order for the agent, and today's merge list |
| Code and checks | The code, the team's rules and the branches. Edit them, paste a git diff, or start empty with your own TypeScript |

## How the AI is kept honest

- **Each combination is merged and run.** Branches go through a three-way merge, then the team's rules and each ticket's checks run on the result. The sample has a clash of three branches that no two of them show. The limit: ten branches, and only faults that somebody wrote a check for.
- **A green check must have been red before.** If none of a branch's own checks fails on the shared code without the branch, the branch goes back. The limit: one check that was red is enough, and the app cannot judge whether it tests the right thing.
- **An answer from an agent is only a proposal.** It is refused if it touches the rules, rewrites checks that already proved something, undoes its own ticket, or is red beside the branches that are going. After two refusals the app hands the order to a person. The limit: an answer that passes can still be poor code, so the merge list names the marked files a person must read.
- **The page says who answered.** With no model connected, or none that gives a usable answer, the sample uses prepared answers and says so. They go through the same checks. The limit: there are none for code you changed yourself.

![A refused answer with the patients it would have hurt, and what it changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parallel-agent-merge-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[Shared code, rules, branches] --> W[worker.ts: own thread, no network]
  W --> E[engine.ts: merge, run, clashes]
  E --> P[React page: plan and merge list]
  P --> O[words.ts: order for the agent]
  O --> A[agent.py on FastAPI]
  A -. optional .-> M[Model gateway]
  A -->|proposal| W
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, Vite |
| Merge and run | `node-diff3` for merging, `diff` for patches, `sucrase` to remove the types |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/parallel-agent-merge-desk/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn mergedesk.main:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **Running your code:** it runs in a worker in your own browser. The server sends that file with a policy that allows evaluation and no connections. A run that is silent for 8 seconds is stopped.
- **Privacy:** code stays in the tab, and a reload keeps it. When you send a branch back, the order with its code goes to the server, which does not store it, and to the model if there is one.
- **Choice of the set:** the most branches with the ones you marked, then the fewest changed lines. Priorities beyond "must" are not known.
- **Merge order:** chosen so that main is green after each merge, when such an order exists.
- **Model:** `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional. At most 60 calls an hour.
- **Limits:** TypeScript types are removed, not checked. Checks must finish at once, without `async`, packages, a page or a database.
- **Not included:** sign-in, a link to a git host, starting agents, running your own CI.
