# Build session workbench

[![Live demo](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/emergent-demo)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646cff?logo=vite&logoColor=white)](https://vite.dev/)
[![Zustand](https://img.shields.io/badge/Zustand-433e38)](https://github.com/pmndrs/zustand)

When software writes screens for people, something has to stop a bad change from reaching them. This workbench edits a
page one step at a time, checks the changes, and holds back publishing until the checks pass.

**Live demo: [off today, run it locally](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/emergent-demo)**

All apps, table rows and names are invented. No AI model is called: a rules engine turns your sentence into edits.

![The build session with its step log and live preview](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/emergent-demo/docs/main.webp)

## Try it

Start it (see Run it) and open http://localhost:8080. A sign-up form is already on the page. Wait for each request to finish before the next.

1. On **Build session**, press **Make the button yellow**. The step log shows the plan and the change, and the preview redraws.
2. Press **Make the button #ff00ff**, then **Add a carousel of featured items**. Both are rejected, the log says why, and the page is unchanged.
3. Press **Add a products table**. A table of 2,000 rows appears in the preview.
4. Open **Publish gate**. **Publish** is disabled with a contrast finding and a long-list finding. Press **Apply fix** on both, then **Publish**.
5. Open **Apps and versions**, and press **Roll back to** v1. The **Publish gate** then flags a retired colour token.

## Screens

| Screen | What it does |
|---|---|
| Build session | Takes a sentence or a preset button, streams the edits into a step log and draws a preview |
| Publish gate | Lists findings, some with a fix button, shows a budget table, publishes and exports a JSON report |
| Apps and versions | Searches a generated gallery of 5,000 apps, compares two versions and rolls back |

## Why it is built this way

- **Edits arrive as data, and a component registry checks them.** The planner asks to insert a component or set a property. The registry refuses unknown components, bad nesting, values outside the design tokens and a page over 40 components. A rollback restores a saved tree without this check.
- **Publish stays disabled while the gate has a finding.** The button and the publish action both run the same audit of accessibility, token drift, list length, script size and first render. A measurement that has not arrived does not count against you.
- **The preview runs in a frame that allows scripts only.** It has its own opaque origin, both sides check the message shape, and the frame checks the tree again before drawing. This contains the preview; the gate itself runs in your browser, not on a server.
- **A rollback puts the saved tree back in the editor.** It does not publish, and versions you publish live in one browser tab, so a reload drops them.

![The publish gate holding back a build with two findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/emergent-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Sentence] --> P[Rules planner] --> R[Registry checks] --> T[(Component tree in browser memory)]
  T -->|postMessage| F[Sandboxed preview frame]
  T --> G[Audit and publish gate]
  N[Node server] -->|static files and /api/budget| B[Browser]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React, Zustand for state, TanStack Query for loading |
| Build | Vite, with separate entries for the app and the preview |
| Server | A small Node server that serves the build with gzip |
| Tests | Vitest with Testing Library, and Playwright with axe |

## Run it

Needs Node 22 or newer. No keys and no database. From this folder:

```bash
npm ci
npm run test:unit
npm run build
npm start   # http://localhost:8080
```

Set `PORT` to use another port.

## Technical details

- **Privacy:** there is no sign-in. Your sentences are handled in the browser; the page only asks the server for its files and `/api/budget`.
- **Planner:** a fixed vocabulary of patterns. It matches letter patterns, not meaning: "Remove the products table" adds a table.
- **Measured budgets:** script size is the gzip size of the app page's first-load chunks, without the preview's own script, with a limit of 200 KB. First render is timed in your browser.
- **Contrast:** buttons and badges with a current colour token are checked against a ratio of 4.5 to 1. The yellow one fails on purpose.
- **Long lists:** a table over 200 rows is flagged until windowing is on. The gallery is always windowed.
- **Data:** the gallery is generated from a fixed seed. Its rows open nothing.
- **Tests:** 35 unit and component tests, plus 4 browser tests in `e2e/publish-gate.spec.ts`. The browser tests need a Playwright Chromium and a machine with IPv6.
- **Limits:** one editable app of at most 40 components, a health check at `/health`, and no saving between reloads.
- **Not included:** code generation by a model, and running code the planner writes. The TSX panel shows text only.
