# Client Release Health Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-release-health-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A team ships a live auction app on iPhone, Android and the web. Before a new version reaches
more people, someone has to decide whether it is safe. This page collects the warning signs,
says go, wait or stop, gives the reasons, and names the team that owns each problem.

**Live demo: [client-release-health-desk-demo.tanglement.dev](https://client-release-health-desk-demo.tanglement.dev)**

All releases, versions and measurements are invented.

![Three releases with their verdicts, and the reasons why the Android one is stopped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-release-health-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The Android card reads **Halt rollout**. Below it are the reasons: bids fail, the app crashes too often, and a required test was skipped.
2. Press **Turn off the new bid sheet flag**. Bids and crashes recover, but the verdict is **Hold**, because the test is still skipped.
3. Press **Run the skipped bid flow test**. The verdict becomes **Ready to widen**.
4. Press the widen button, which now reads "Widen to 50%". The verdict falls back to **Hold**, since nobody at the new size has used the app yet. Press **Add one hour of traffic** and it is ready again.
5. Open the **Web** card and press **Ship the payment form patch**. Checkout recovers and the card reads **Ready to widen**. **Release log** lists what you did.

## What it does

| Part | What it does |
|---|---|
| Platforms | One card each for iOS, Android and Web, with verdict, share of users and crash-free rate |
| Why | The reasons behind the verdict, the owner of each, and buttons for the fixes on offer |
| Critical flows | Joining a stream, bidding and checkout: success against the last release, and speed against a budget |
| Required checks | The tests a release must pass, with the ones that failed or were skipped marked |
| Release log | Your actions in this visit and the verdict after each |

## Why it is built this way

- **The verdict is worked out, not typed in.** One function reads the signals and returns the verdict with its reasons. A single stop reason beats the rest, and a single wait reason beats go. The limit: it judges what it is given, so a release sent with empty lists of flows and checks can pass.
- **More users means new evidence.** Widening a release sets its session count to zero, and it waits until 2,000 sessions arrive at the new size. The limit: it counts sessions, not hours or kinds of phone.
- **Each problem has an owner.** A failing flow goes to the product team. Crashes, checks, old libraries and a missing rollback go to the platform team. The limit: the split is fixed in the rules, with two teams.
- **A build pipeline gets the same answer as the page.** `POST /api/gate` runs the same function as the screen. The limit: it only answers. It does not store the release or stop a rollout by itself.

![Android ready again after the fixes, with each action in the release log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-release-health-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Sample releases] --> P[React page]
  P --> G[Gate rules]
  C[Build pipeline] -->|POST /api/gate| H[Node HTTP server]
  H --> G
  G --> V[Verdict, reasons, owners]
```

The page runs the rules in the browser. The server runs the same file for the pipeline.

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| Server | Node's own HTTP server, with no web framework |
| Rules | TypeScript functions in `src/core/gate.ts` |
| Tests | Vitest |

There is no database and no AI model.

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run typecheck
npm run build   # builds the page and the server
npm start       # http://localhost:8080
```

## Technical details

- **Stop rules:** fewer than 99.5% of sessions free of crashes, or a flow at least 1 point under the last release.
- **Wait rules:** a flow at least 0.3 points under, a flow over its time budget, a check that did not pass, a library with a pending security fix, no tested rollback, or too few sessions.
- **Sizes:** a rollout goes from 1% to 10%, 25%, 50% and 100% of users.
- **API:** `GET /api/releases` returns the sample releases with their verdicts. `POST /api/gate` answers 400 for text that is not JSON or is over 20 KB. A record gets 422 when a required field is missing. The name of a check or a library is not required.
- **Privacy:** what you do stays in the page. Actions are not sent to the server, and a reload brings the sample back.
- **Tests:** ten tests cover the three starting verdicts, the block on widening a stopped release, the wait after widening, the fixes, the rollback rule and the API's handling of bad input.
- **Not included:** real crash or speed feeds, links to app stores or rollout tools, sign-in, or saved state. The fix buttons change sample numbers only.
