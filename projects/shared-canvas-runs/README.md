# Shared Canvas Runs

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-canvas-runs-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![tRPC 11](https://img.shields.io/badge/tRPC-11-2596BE?logo=trpc&logoColor=white)](https://trpc.io/)

A small film team plans a shot on one board: a brief, a picture, music, a clip and the final cut. Each
step costs credits, and two people often work at once. This app redoes only the steps that
changed, and stops one person's text from wiping out another's.

**Live demo: [shared-canvas-runs-demo.tanglement.dev](https://shared-canvas-runs-demo.tanglement.dev)**

The shot, the models and their prices are invented. No real AI model runs; stand-ins draw simple placeholder results.

![The canvas after a run, with status and cost for each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-canvas-runs/docs/main.webp)

## Try it

1. Press **Run flow**. Six steps are made for 89 credits. Under **Last run**, Music shows two tries, because its stand-in times out once.
2. Select the **Music** step, change **Mood** and press **Save change**. Music and **Final cut** are marked out of date.
3. Press **Run flow** again. Two steps are made for 20 credits and four are reused, which saves 69.
4. Select **Brief**, press **Teammate edits the brief in 5 s**, and type in **What the shot is about** without saving. After the edit arrives, press **Save change**. Your edit is refused with a message.
5. Select **Video**, enter `fail` as **Camera move**, save and run. The clip fails, the final cut is skipped, and the other steps still have a result.

## What it does

| Part | What it does |
|---|---|
| Shot board | The canvas: add, move, connect and remove steps, and see who else is here |
| Selected node | The text of one step, its model when there is a choice, and after a run a short code for the result and what it was built from |
| Last run | Status, tries and credits per step, with the total spent and saved |
| Open second window | Joins the same canvas as another guest, with their selection shown |
| Reset canvas | Puts the starting shot back and forgets the saved results |

## Why it is built this way

- **An edit redoes only what depends on it.** Each result is stored under a key made from the step's settings and the keys before it. Same key, same result. The canvas keeps 200 results, so an old one can be dropped and made again.
- **A text edit against an old version is refused.** Each step has a version number, and the server compares it. The refused text is replaced by the saved one, so copy it first. Moves have no such check: the last one wins. Removing a step has none either.
- **One failed step does not stop the rest.** A step gets two tries. After that, only the steps that need its result are skipped. A failed try costs no credits here. A real service might charge for it.
- **A connection has to fit.** The server refuses a link that carries the wrong kind of result or makes a loop. It checks the kind, not the content.

![A refused edit on the brief, with the teammate's text](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-canvas-runs/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React Flow, Zustand] -->|tRPC edits| S[Node server]
  S --> R[Room: one order of edits]
  R -->|WebSocket copies| B
  R --> E[Run engine]
  E --> K[Results by key]
  E --> M[Stand-in models]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, React Flow, Zustand, bundled with esbuild |
| Server | Node 22, tRPC 11 for edits, `ws` for live copies, zod for input checks |
| Data | In memory, no database |
| Tests | The Node test runner through `tsx` |

## Run it

Needs Node 22.

```bash
cd projects/shared-canvas-runs
npm install
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** the code in the page address is the only key to a canvas. Anyone with the address can edit it, and guest names are not verified.
- **Limits:** 30 steps per canvas, 8 people per canvas and 60 canvases per server. When a new canvas needs room, the one unused for longest is dropped.
- **Runs:** one run at a time per canvas. Steps that do not depend on each other run together. An edit made during a run counts from the next run.
- **Data:** canvases are lost on restart.
- **Tests:** cover reuse, parallel steps, retry and skip, refused edits, refused links and out of date marks.
- **Not included:** real image, video or music models, accounts, saved canvases or undo.
