# Code-synced part modeler

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://code-synced-part-modeler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![CodeMirror](https://img.shields.io/badge/CodeMirror-6-d30707)](https://codemirror.net/)

People who design parts by writing code need the code and the 3D picture to agree, even when
the picture is slow to arrive. This app is a small modeler where you edit the code, click the
shape, or ask for a change in words.

**Live demo: [code-synced-part-modeler.demo.tanglement.ai](https://code-synced-part-modeler.demo.tanglement.ai)**

The bracket and standoff parts are made up.

![The code editor, the 3D bracket and the selection panel side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/code-synced-part-modeler/docs/main.webp)

## Try it

1. Click the pale ring of the round **boss** in the middle of the part. Its line lights up in the editor.
2. Under **Selection**, change radius to 18 and press Enter. That number changes in the code.
3. Press **Send 3 fast edits, slowest first**. The **Engine replies** list shows older replies as dropped.
4. Tick **turn the stale-reply guard off** and press the button again. An older model lands on top and the bar says **3D view is STALE**.
5. Under **Ask for a change**, pick **make the boss 20 tall**, press **Propose (rules)**, then **Apply to the code**. The "ignore all previous instructions" sample is refused.

## What it does

| Part | What it does |
|---|---|
| Code editor | Two part files with their own undo history |
| 3D view | Orbit by dragging, click to pick |
| Ask for a change | A proposal from rules or a live model, applied only when you press the button |
| Engine replies | The latest six results: applied, dropped or error |
| Planner checks | Twelve labelled requests run through the rules planner |

## How the AI is kept honest

- **A request only makes a proposal.** The limit: your own typing needs no button.
- **A model's edit is checked before you see it.** It must name something in the program, and the edited program must still run. The limit: it can pick the wrong shape or size, so read the proposal first.
- **A late reply does not replace a newer one.** Each run has a revision number, and with the guard on a reply older than the newest one for that file is dropped. The limit: the slow engine is a delay added in the browser, and the guard can be switched off.

![The 3D view marked stale with the guard off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/code-synced-part-modeler/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Code editor] --> S[Revision tracking]
  S -->|job| W[Web Worker engine]
  W -->|reply| S
  S --> V[3D view]
  Q[Request] --> H[Node server]
  H --> R[Rules planner]
  H --> M[Model gateway, optional]
  R --> P[Proposal]
  M --> P
  P -->|Apply| E
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, CodeMirror 6 and three.js |
| Engine | A small modeling language in `src/lang.ts` |
| Server | Node 22 with `node:http`, no runtime dependencies |
| Build and tests | esbuild, `tsc` and `node:test` |

## Run it

`package.json` asks for Node 22 or later.

```bash
npm ci
npm test
npm run eval
npm run build && npm start   # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` for the live model. The server posts to `/v1/chat/completions` there with no key and no model name. Without it, the rules planner answers.

## Technical details

- **Edits:** a change from the panel or a proposal is one text splice, so the text outside it stays as it was.
- **Saving:** nothing is saved. Reloading the page brings back the sample files.
- **Scores:** the labelled cases and the rules were written together, so they catch regressions, not accuracy.
- **Not included:** holes are drawn as cylinders and not cut from the solid. There is no export and no real geometry kernel.
