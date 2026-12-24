# Integration delivery sprint board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://integration-delivery-sprint-board-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Redux](https://img.shields.io/badge/Redux-764ABC?logo=redux&logoColor=white)](https://redux.js.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Four teams have to land one change together. This app checks whether the work is ready to
start, reviews a developer's change with reasons and fixes, and moves each card from design
to deployment only when its evidence is ticked.

**Live demo: [integration-delivery-sprint-board-demo.tanglement.ai](https://integration-delivery-sprint-board-demo.tanglement.ai)**

The teams, owners and cards are invented.

![The sprint board with five cards in five stages and a refused move above them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-delivery-sprint-board/docs/main.webp)

## Try it

1. On **1 · Cross-team initiative**, press **Run the readiness check**. The verdict is "pass".
2. Press **Remove a contract** and run the check again. The verdict is "block", with the fix next to it. Press **Forget an owner** and run it once more: now it is "needs-info".
3. Open **2 · Mentoring review** and press **Review this change**. You get four notes, with the one to fix before merge at the top.
4. Open **3 · Sprint delivery**. On INT-5, press "Move to build". It is refused, because no contract is agreed. Tick `contract` on that card and press it again.
5. On INT-4, press "Move to deployed". The refusal names two gaps: no alert and no rollback step. Press **Reset sprint** when you are done.

## Screens

| Screen | What it does |
|---|---|
| **1 · Cross-team initiative** | Checks owners, contracts, blocked days and circular dependencies in a plan you can edit as JSON |
| **2 · Mentoring review** | Reads a code change against six team rules and says what breaks, how to fix it, and what to ask first |
| **3 · Sprint delivery** | Shows cards in five stages with their evidence, and the sprint load against 28 points |

## Why it is built this way

- **A missing owner or contract is not guessed.** One that is not recorded gives "needs-info", which ranks above "block". An owner recorded as empty gives "block". The limit: blocked days that are missing, or written as text, count as not blocked. An owner entered as a single space counts as an owner, and an empty plan passes.
- **A gate names the gaps it finds.** A move to the next stage lists each missing piece of evidence for that stage at once. The limit: evidence is a tick box. The app does not look at a real test run, alert or contract.
- **The server owns the rules.** The page asks for a move and shows the answer. A direct request that skips a stage is refused too. The limit: a gate looks only at its own evidence, so a contract unticked after the build stage does not stop the card later.
- **Review notes explain the damage.** Each note has the line, what goes wrong, and a fix, with the serious ones first. The limit: the rules match text line by line. A `fetch` that handles its errors is still flagged, and a problem outside the six rules is missed.

![The review of a sample change, with the note to fix before merge first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-delivery-sprint-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> R[Redux store for the board]
  R --> S[Node HTTP server]
  P -->|plan or code change| S
  S --> I[Readiness rules]
  S --> V[Review rules]
  S --> G[Stage gates]
  G --> B[Board in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18 and Redux Toolkit, bundled with esbuild |
| Server | Node's own HTTP server, with no web framework |
| Rules | TypeScript functions, with no AI model |
| Tests | Node's test runner |

There is no database.

## Run it

Needs Node 22 or later.

```bash
npm ci
npm run typecheck
npm test
npm run build   # builds the server and the page
npm start       # http://localhost:8080
```

## Technical details

- **Readiness:** a dependency blocked for more than 3 days gives "review" and the advice to escalate. A circular dependency is written out team by team.
- **Sprint load:** the sample holds 26 points of 28. Going over is shown on the page and does not stop a move.
- **Privacy:** the plan and the code you paste go to the server for the check and are not stored. No outside service is called.
- **Shared board:** the board lives in the server's memory. Visitors share it, and a restart or **Reset sprint** restores it.
- **Limits:** a code change can have 6,000 characters and a request 12,000. The server checks that a plan has lists of teams and dependencies, but not what is inside them.
- **Tests:** nine tests cover the readiness rules, the review notes, the gates, the sprint load and the server's answers.
- **Not included:** sign-in, saved data, new cards, and links to a real issue tracker or code host.
