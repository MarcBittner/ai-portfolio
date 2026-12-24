# AI Workflow Crash Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-3a35a8)](https://workflow-crash-rehearsal-demo.tanglement.dev)
[![Projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178c6)
![Node.js](https://img.shields.io/badge/Node.js-339933)
![Fastify](https://img.shields.io/badge/Fastify-000000)
![React 18](https://img.shields.io/badge/React-18-61dafb)
![SQLite](https://img.shields.io/badge/SQLite-003b57)

An AI prototype works in the demo. Then a process dies half way, an answer gets lost, or the model invents a phone number. This app breaks a small AI workflow in 22 ways and shows what is left behind: a proof ordered twice, a wrong number published. Then you switch on six guards and see which failure each one stops.

**Live demo: [workflow-crash-rehearsal-demo.tanglement.dev](https://workflow-crash-rehearsal-demo.tanglement.dev)**

The business, its message and the outside services are invented.

![The workflow with its 22 failure runs, 12 of them red, and the guards beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workflow-crash-rehearsal/docs/screenshot.png)

## Try it

1. Press **Reset sample data** and wait for the runs. The prototype passes without a failure. With one failure, 12 of 22 runs go wrong.
2. In the row **Order the print proof**, press **Killed after the call**. The log shows the worker die, a new one start from the beginning, and a second post and a second proof go out.
3. Press **Turn on all guards**. No run goes wrong now. 19 end right and 3 stop and ask a person.
4. In the row **Email the customer**, press **Killed after the call**. Nobody can look up whether the email went out, so you decide. Press **It went out, close the run**. The run ends right.
5. Switch off **Look before ordering again**. Two runs break, both on the print proof.

## What it does

| Part | What it does |
|---|---|
| **The workflow, one failure at a time** | Six steps, each with the failures that can hit it. Press a run to read its log and what it left behind |
| **Guards** | Six switches. A change starts the 22 runs again and marks the ones whose result changed |
| **You are the person** | On a run that stopped at the email, you answer and the worker goes on from its journal |
| **Use your own message** | Write a customer's message and the record as it stands now, then press **Read and rehearse** |

## How the AI is kept honest

- **A value must stand in the message.** The model may only copy. Code looks for each value word for word in the message and refuses the answer otherwise. A value in the wrong field still passes.
- **A failed model does not stop the work.** If the model is down or its answer is refused, rules read the message. In the rehearsal, the editor sends back a reading by rule that misses a change.
- **The page says who read the message.** It shows "Read by the model" or "Read by rule, not by a model".
- **An approval counts for one version of the record.** If a colleague edits the record after the approval, the update is turned down and the editor is asked again. This works because the record system compares versions.
- **The verdict comes from the outside.** The app counts posts, proofs and emails at the services. It does not trust what the worker reports about itself. Those services are stand-ins inside the app.

![A run with all guards on that stopped at the email and asks a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workflow-crash-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|one run at a time| A[Fastify server]
  A -->|reads the message once| M[Model, or rules]
  A -->|job| W[Worker process]
  W -->|HTTP calls| O[Stand-in services with one failure]
  O -->|kills| W
  W <-->|steps started and done| J[(SQLite journal)]
  O --> V[Verdict from what is left]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Node.js, TypeScript, Fastify |
| Worker | A separate Node.js process, killed with `SIGKILL` |
| Journal | SQLite through `node:sqlite` |
| Page | React 18, Vite 6 |
| Tests | Vitest |

## Run it

Needs Node.js 22.13.

```bash
cd projects/workflow-crash-rehearsal
npm ci
npm test
npm run build
PORT=8080 npm start
```

Then open port 8080 on your machine. To read messages with a model, set `LLM_GATEWAY_URL` to an OpenAI-compatible address, and `LLM_MODEL` and `LLM_API_KEY` if it needs them.

## Technical details

- **Real failures.** A killed worker is a killed process. A lost answer is a request that gets no reply within 400 ms. A stand-in editor gives the approval.
- **The model in the runs.** The message is read once, before the runs. The runs repeat that reading, so 22 runs cost one model call. The model's failures are staged: no answer, half an answer, or one digit changed.
- **What the guards rest on.** The map service remembers keys, and proofs can be searched by run number. The mail service has neither.
- **Privacy.** A message is held in memory during its runs. The journal lies in a temporary folder and a run's lines are deleted when it ends. With a gateway set, the model gets it.
- **Limits.** One run at a time for all visitors, up to 60 in line. A message holds up to 2000 characters. One failure per run, no pairs of failures.
- **Tests.** The expected result of each of the 22 failures was worked out by hand, without guards and with all guards. Six more tests turn one guard off each.
- **Not included.** Real services, sign-in, a job queue, and runs that survive a restart of this demo server.
