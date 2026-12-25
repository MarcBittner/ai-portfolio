# Pay case desk: who may approve a pay change

[![Live demo: off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/pay-case-desk-node-react)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Pay offices open cases such as a housing allowance change or a new direct deposit account.
This app keeps each case moving through written rules: who may decide it, and which ones a
security officer must check.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/pay-case-desk-node-react)**

All people, employees and amounts are invented.

![Case list with sign-in buttons and a guided path](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pay-case-desk-node-react/docs/main.webp)

## Try it

Start the app (see Run it), then:

1. Press the pay clerk's sign-in button, then **Open case**. A message says which case was opened.
2. Still as the clerk, press the in review button on C-1001. The answer is 403: needs a supervisor.
3. Sign in as the pay supervisor. Press the approved button on C-1002, a retroactive pay case of 8,750. The answer is 422, so press needs security instead.
4. Sign in as the security officer and press approved on C-1002.
5. Sign in as the supervisor again, press **Open case**, then press in review on the new case. It is refused: you cannot decide your own case.

## What it does

- **Sign-in:** a list of three invented users, a clerk, a supervisor who is also a clerk, and a security officer.
- **Cases:** a list with a status filter and a button for each next status.
- **Open a case:** type, employee number, amount and note.
- **Request trace:** recent calls to the API router with the user, the status code and why a call was refused.
- **Guided path:** a button that walks six steps. It can send the previous sign-in and be refused, so use the buttons as above.

## Why it is built this way

- **The approval rules are one function.** `mayTransition` decides each status change, so the rules can be read and tested in one place. Checks on opening a case sit elsewhere.
- **A supervisor cannot approve any amount over 5,000 or any direct deposit change.** Those must go to a security officer. While such a case is in review, the supervisor can reject it, unless they opened it.
- **A repeated request can be made safe.** A new case sent twice with the same `Idempotency-Key` by the same user returns the case already opened, marked as replayed. Without a key, each send opens a case. Keys are lost on restart.
- **Refusals leave a record.** The API router keeps its last 40 calls with the reason, in memory, and each signed-in user can read them. Health checks, and requests the server turns away before the router, such as invalid JSON, are not listed.

![A refused approval listed in the request trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pay-case-desk-node-react/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON with bearer token| N[node:http server]
  G[API Gateway style event] --> L[Lambda handler]
  N --> R[Router and rules]
  L --> R
  R --> M[(Cases, keys and trace in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Web | React, bundled with esbuild |
| API | TypeScript on Node, `node:http` with no runtime package |
| Data | In memory |
| Tests | The Node test runner against the router and the Lambda handler |

## Run it

Needs Node 22.

```bash
npm ci
npm run typecheck
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Sign-in is a demo:** there is no password. A token is signed with HMAC-SHA256 and lasts 15 minutes. The signing secret is random for each process unless `TOKEN_SECRET` is set. A real identity provider would replace the check in `src/auth.ts`.
- **Input:** the employee number must be an E and four digits. The API refuses a number outside 0 to 1,000,000, but a blank amount counts as 0. So does one the page cannot read, such as a number typed with commas. A note is cut to 300 characters. The Node server refuses API request bodies over 8,000 characters.
- **Data:** four cases at start. Changes are lost on restart.
- **Tests** cover bad and expired tokens, repeated keys, input checks, the approval rules, the trace and the Lambda entry point. The page has no tests.
- **Not included:** a database, a real identity provider and a cloud deployment.
