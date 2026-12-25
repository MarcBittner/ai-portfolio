# Benefits phone line flow desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://benefits-line-flow-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)

People call a state agency to ask where their unemployment payment is. One wrong branch in
the phone menu can hang up on them. This demo runs test calls through an Amazon Connect
contact flow before it goes live, and shows what the agent sees when a person picks up.

**Live demo: [benefits-line-flow-desk-demo.tanglement.dev](https://benefits-line-flow-desk-demo.tanglement.dev)**

All callers, claims and agents are invented.

![Test calls with three failures and publishing blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefits-line-flow-desk/docs/main.webp)

## Try it

1. Press **Reset demo**, since visitors share one desk. Press **Run 9 test calls**. Three fail: a Spanish caller lands in the English queue, and two calls are cut off when the claims system is slow or down.
2. Under **Branches you can rewire**, set **If the Lambda fails or times out, go to** to **Check caller language**, and **If the caller chose Spanish, go to** to **Set queue: Claims Español**.
3. Press **Run 9 test calls** again. It reads "All 9 test calls pass." Press "Publish version 8".
4. Open **Phone and agent desktop** and press **Call** with the fields as they first appear. The caller hears why the payment is held. The agent desktop shows the claim and "identity document missing". Press **Documents requested**.
5. Open **Reports**. After the reset in step 1, the report counts your call and its record shows your wrap-up.

## Screens

| Screen | What you do there |
|---|---|
| Contact flow | Run the test calls, rewire two branches, publish or roll back, and see the CloudFormation |
| Phone and agent desktop | Place a call, hear the prompts as text and see the agent pop-up |
| Reports | Read queue figures and the latest contact records |
| Queues and routing | Read the queues, routing profiles and quick connects |

## Why it is built this way

- **The flow is written as Amazon Connect flow JSON.** The demo's engine runs that JSON, and the CloudFormation made from it takes the Lambda address as a parameter. Limit: the engine here is its own, it was not imported into Amazon Connect, and the queue IDs are placeholders.
- **The server refuses to publish while a test call fails.** It runs the nine calls itself, so the greyed-out button is only a convenience. Limit: the calls do not try a full queue.
- **A slow claims lookup is tried twice, then takes the error branch.** The flow decides where the caller goes next. Limit: the delay is simulated, and a system that is down is not retried.
- **Calls on the waiting change stay out of the records.** Choose it under "Flow" to try the change without moving the reports. Limit: wait and handle times on recorded calls are made-up figures.

![The agent desktop with the held claim on screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefits-line-flow-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> S[Node server]
  S --> D[Desk: versions and records]
  D --> T[Nine test calls]
  T --> E[Flow engine]
  D --> E
  E --> L[Lambda handler]
  L --> C[Invented claims]
  D --> F[CloudFormation for the live version]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React with TypeScript, bundled by esbuild |
| Server | Node.js `http` module, TypeScript |
| Phone flow | Amazon Connect flow language JSON and a Lambda handler, both run locally |
| Tests | `node:test` run through tsx |

## Run it

The commands below were run on Node.js 22.

```bash
cd projects/benefits-line-flow-desk
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Versions:** version 7 is live at the start and version 8 waits. Version 8 adds the hold message and carries two wiring mistakes.
- **Limits of the engine:** it covers the block types these flows use. Queue capacity and routing delays are shown, not enforced.
- **State:** records live in memory, are reset on restart or with "Reset demo", and are shared by visitors. The newest 500 are kept, and past that new contact IDs repeat.
- **Privacy:** there is no sign-in. The claimants are written in `src/claims.ts`.
- **Tests:** `test/desk.test.ts` covers branch targets, the nine calls, publish and rollback, the agent pop-up, the retry, unrecorded calls, routing and the template.
- **Not included:** a connection to an AWS account or a phone number, speech or keypad audio, Amazon Lex, Contact Lens and a model.
