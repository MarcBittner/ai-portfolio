# Wall Check Before Go-Live

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dms-wall-go-live-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A law firm connects its document management system (DMS) to a searchable library. Someone must
prove, before launch, that search shows nobody a document an ethical wall keeps from them. This app compares both sides,
says whether the firm may go live, and orders the repairs.

**Live demo: [dms-wall-go-live-gate-demo.tanglement.dev](https://dms-wall-go-live-gate-demo.tanglement.dev)**

All firms, people and matters are invented.

![Go-live decision and the grid of people and workspaces](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dms-wall-go-live-gate/docs/screenshot.png)

## Try it

1. The first firm says **Do not go live**, with 36 breaches. In the row of Lucia Ferreira, select the red cell under `WS-4471`. The table shows the step that differs: only the DMS sees that this person is screened through another group.
2. Press **Write the ticket**. 154 export rows are cut down to the 10 that still give the wrong answer, with the firm's names replaced. **Open the reproduction here** loads them.
3. Go back to **Halden Pryce** and press **Go to the repairs**. Press **Try it** next to **Read the missing documents**. Breaches rise from 36 to 44: more documents arrive before the wall works. Press **Undo last**.
4. Try **Open groups inside groups**, **Run a permission sync**, **Correct the SSO IDs in the DMS** and **Read the missing documents**, in that order. The verdict becomes **Go live only without** WS-4560. Press **Hold back** WS-4560 and it becomes **Go live**.
5. Set **Missing access you accept (%)** to 1. The verdict changes: a document with a password is still missing.

## What it does

| Part | What it does |
|---|---|
| Verdict | Go, go without some workspaces, or do not go, from four rules and two limits you set |
| Who finds what | Each person against each workspace: breach, missing, walled off or correct |
| Trace | One person and one document, step by step on both sides |
| Ticket | Owner, evidence, repairs tried, and a small file that reproduces the fault |
| Repairs | Owner, effect if done now, and what is left when done in order |
| Why the two sides differ | The causes found, their size, and an example |
| The exports, and your own | Edit the ten files or load your own |

## How the AI is kept honest

- **The model never decides access.** Verdict, causes and repairs are plain rules. A model may only word the summary of a ticket, and may word it badly.
- **The model gets renamed facts.** It sees `user-1` and `DOC-1`, not the firm's names. The ticket's file still holds request ids and error codes from the sync log.
- **Code checks the text.** A summary is refused if it leaves out the person or document, adds an id or a number, claims a fix, or uses a real name. It catches a fault told the wrong way round only in common wordings, so read it before you send it.
- **It works without a model.** Rules then write the summary. The screen says which you read. A silent model costs a wait of about 12 seconds.
- **The reproduction is loaded and asked again.** If its answer differs, no ticket is written. It proves the fault in this app's rule, not in the connector.

![A trace and its ticket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dms-wall-go-live-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, holds the exports] -->|JSON| A[FastAPI]
  A --> P[Export reader]
  P --> R[Access rule, run on both sides]
  R --> G[Verdict and trace]
  R --> F[Repairs tried on a copy]
  R --> M[Small reproduction, renamed]
  M --> T[Ticket]
  T -.->|optional| L[Language model, chat completions API]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | React 18, TypeScript, Vite |
| Data | CSV and JSON exports, no database |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t dms-wall-go-live-gate .
docker run --rm -p 8080:8080 dms-wall-go-live-gate
# optional: -e LLM_GATEWAY_URL=http://host:port -e LLM_MODEL=name
```

Then open `http://localhost:8080`.

## Technical details

- **Access rule:** a wall comes first, then the person's own entry, a group's no-access, a group's grant, then the default. It is simplified, so check it against the firm's own DMS before you rely on it.
- **Causes:** the app corrects the library's copies until its answer is right, fewest first.
- **Repair order:** at each step it picks the repair that leaves the fewest breaches, then the least missing access. A better order can exist.
- **New walls:** the expected wait is the sync interval or the time of one full pass, whichever is longer. A wall that began longer ago than your limit and is still not in the library's copy fails the rule.
- **Documents on their way:** a document that would open a breach once it is searchable also holds the launch.
- **Privacy:** the server stores nothing you load. With a model connected, the renamed facts and the visitor's network address go to that model's address.
- **Limits:** 2 MB per request, and 20,000 pairs of people and documents.
- **Data:** three invented firms in `src/wallgate/samples`.
- **Tests:** cases worked out by hand, and 150 random firms compared with a second version of the access rule.
- **Not included:** live DMS or directory connections, sign-in, sending tickets.
