# Deploy check for parked agent runs

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://parked-run-deploy-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react)](https://react.dev/)
[![Postgres 17](https://img.shields.io/badge/Postgres-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

For teams that run AI agents which stop and wait for a person to approve something. When the workflow changes while a run is waiting, the run may pay an amount nobody approved, or send something twice. This app shows what a change would do to each waiting run, and then ships it safely.

**Live demo: [parked-run-deploy-check-demo.tanglement.dev](https://parked-run-deploy-check-demo.tanglement.dev)**

All orders, customers, pull requests and runs are invented.

![Seven waiting runs with a verdict for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parked-run-deploy-check/docs/screenshot.png)

## Try it

1. Press **Check parked runs**. Two runs get **Moves**, three get **Asks again**, two stay on version 3. Below, a table shows what the usual ways of shipping would do to the same runs.
2. Press **Deploy this change**. Version 4 goes live. Then press **Open** RF-102.
3. Press **Approve the old message**. It asked about $70.00, and the run now asks about $62.00, so the answer is refused.
4. Press **Approve and kill the worker**. The worker dies right after the refund. Another one takes over. The refund was asked for twice and carried out once.
5. Press **Close**, then **Edit the workflow**. Change a step and check again.

## What it does

| Part | What it does |
|---|---|
| The change | Shows the lines that differ from the live version, or lets you edit the YAML |
| Parked runs | Lists what each approver was asked, and the verdict with its reason |
| Shipped in the usual ways | Counts repeated sends, unapproved calls and skipped steps for three other ways to ship |
| Trace | Shows the steps, workers, messages and model cost of one run |
| Start a run with an event | Sends an event with your own payload. A second delivery starts nothing |

## How the AI is kept honest

- **A run is replayed, not guessed at.** Finished steps are compared with the new version, with this run's values filled in. The same change can be harmless for one run and not for the next. Read steps are not called again for this, so newer data in the outside system is not noticed.
- **An approval covers one exact call.** The question stores the tool and its values. Before the call is sent, the engine compares both again. This covers steps named in the `for` line of an approval. The $10 credit has none and goes out without a question of its own.
- **Finished sends are left alone.** If a new version would change, skip or come before a step that already sent something, the run finishes on its old version.
- **A dead worker does not mean a second refund.** Each send carries a key made of run and step. The outside system must honour that key. Here it is a table in the same database.
- **Model text is checked by code.** It must contain the listed values and no number of its own. Otherwise the fallback text of the workflow is used, and the trace says so. The tone and the other words are not checked.

![One run: the old message withdrawn, the new one approved, one refund](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parked-run-deploy-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> N[NestJS API]
  E[Event] --> N
  N -->|replay and verdict| P[plan.ts]
  N --> D[(Postgres: versions, runs, journal, cards)]
  N -->|starts and restarts| W[Worker process]
  W -->|claims runs| D
  W -->|model steps| G[Chat completions address]
  W -->|send with a key| L[(ledger table as outside system)]
```

## Stack

| Layer | Choice |
|---|---|
| API and worker | TypeScript, Node 22, NestJS, `pg` with parameterised SQL |
| Page | React 19, bundled with esbuild |
| Data | Postgres 17, started inside the container |
| Tests | The Node test runner against a real Postgres and a real worker process |

## Run it

Needs Docker, or Node 22 and a Postgres database.

```bash
docker build -t parked-run-deploy-check .
docker run -p 8080:8080 parked-run-deploy-check
```

Without Docker:

```bash
export DATABASE_URL=postgres://postgres@127.0.0.1:5432/app
npm ci
npm run build
npm start
```

## Technical details

- **Rule:** `src/plan.ts` gives the verdicts, `src/engine.ts` moves the runs, `src/definition.ts` reads and checks the YAML.
- **Deploy:** one transaction. It locks the waiting runs and works the verdicts out again. If an answer came in since the check, it stops with 409 and changes nothing. Runs that are moving at that moment keep their version.
- **Model:** set `LLM_GATEWAY_URL` to an address that speaks the OpenAI chat format, and `LLM_API_KEY` and `LLM_MODEL` if it needs them. Sample runs start with prepared texts and an invented token count.
- **Privacy:** each browser gets a workspace of its own, held by a random id. Up to 200 are kept, and the longest unused go first. There is no sign-in.
- **Limits:** the data starts afresh when the container restarts. Conditions can compare values and join them with `and`. Steps run one after another.
- **Tests:** verdicts worked out by hand, 60 random workflow edits run to the end, double clicks, a killed worker, a dead model. They need `DATABASE_URL`. Run `npm test`.
- **Not included:** real connections to Linear, GitHub or a payment provider, timers, agent memory, and evals of the model text.
