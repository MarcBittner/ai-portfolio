# emergent-demo: build session workbench

![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)
![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=000)
![Zustand](https://img.shields.io/badge/state-Zustand-433e38)
![React Query](https://img.shields.io/badge/data-TanStack%20Query-ff4154)
![Vite](https://img.shields.io/badge/build-Vite-646cff?logo=vite&logoColor=fff)
![Playwright](https://img.shields.io/badge/e2e-Playwright-2ead33)

Independent portfolio demo built for Emergent; not affiliated with Emergent and not their product.

What a user of an agent app builder sees, and the frontend guarantees that make it safe at scale. A plan streams into a step log, the component tree renders node by node in a sandboxed preview, every change passes design-token, accessibility and performance gates, and a build is published or rolled back. All apps, rows and numbers are synthetic.

**Live (after deploy):** https://emergent-demo.demo.tanglement.ai

## Why this fits Emergent

Emergent's agents generate apps for a very large number of users, and the posting asks a staff frontend engineer to own what sits between a generating agent and a person's screen: frontend architecture, a design system, performance, accessibility and security. This demo is that layer, built as a working system rather than a slide:

- **The agent proposes, the registry decides.** Agent output is data (insert a node, set a prop), never code that runs. A raw colour or an unregistered component is rejected, and the rejection appears in the step log.
- **The preview is sandboxed.** The generated page renders in an iframe with `sandbox="allow-scripts"` only (opaque origin, no forms, no popups) and talks to the host through a versioned, validated `postMessage` bridge.
- **Publishing is a gate, not a report.** WCAG contrast, labels, heading order, table captions, design-token drift and a performance budget each carry a finding with an Apply fix, and Publish stays disabled until the build is clean.
- **Scale is in the design.** A gallery of 5,000 generated apps and a 5,000-row table are windowed, and the initial JavaScript is measured against a 200 KB gzip budget on the server build.
- **Versions are first class.** Two component trees can be diffed node by node, and rollback restores the saved tree exactly.

It is a demo built to show how I would approach the work. It makes no claim of production use at Emergent or of any knowledge of Emergent's code.

## Try this (about three minutes)

1. The sign-up form is already loaded. In **Build session** press **Make the button yellow**. The plan streams into the step log and the sandboxed preview redraws node by node.
2. Press **Make the button #ff00ff** and **Add a carousel of featured items**. A raw colour and an unregistered component are rejected, with the reason in the log, and the page is unchanged.
3. Press **Add a products table**. 2,000 rows into the DOM breaks the list budget.
4. Open **Publish gate**. Publish is disabled with a contrast finding and a performance finding. Press **Apply fix** on each, check the measured JavaScript size and first-render time, then press **Publish** (and **Export report**).
5. Open **Apps and versions**. Scroll the gallery of 5,000 apps (about a dozen DOM rows), compare v2 with v3, then **Roll back to v2**. Rolling back to v1 brings back a retired design token that the gate flags as drift.

## Where AI is used, and where tested code decides

No AI model is called anywhere in this demo, and the page says so ("Rules engine (no model)"). In a real builder a model would write the plan; here a rules engine turns a sentence into the same operations. Everything that decides what reaches a user is ordinary tested code: the registry validator, the accessibility audit, the token drift check, the budgets and the publish gate. They do not depend on who proposed the edits.

## Technical details

- Stack: React 18, TypeScript (strict), Vite (two entries: the app and the preview), Zustand, TanStack Query, Vitest with Testing Library, Playwright with `@axe-core/playwright`. A small Node server serves the build with gzip, `/health` and `/api/budget`.
- `web/core/`: `schema.ts` (component registry, design tokens, retired tokens), `validate.ts` and `ops.ts` (checked operations), `planner.ts` (rules, one operation per node), `audit.ts` (WCAG contrast, labels, headings, captions, token drift, budgets), `diff.ts`, `report.ts`, `bridge.ts` (typed messages and runtime guards), `apps.ts` (seeded generator for 5,000 apps), `window.ts`.
- `web/preview/`: the sandboxed document. It validates every incoming tree again before rendering and refuses an invalid one. Tables window their rows when `virtualize` is on.
- `web/store.ts`: Zustand store with undo, streaming of operations, versions, rollback and measured metrics.
- `src/budget.ts`: sums the gzip size of the entry chunk and its static imports from the Vite manifest; the same function is used by the server and by the unit test.
- Tests: Vitest for the registry, planner, audit and fixes, bridge, diff, rollback, preview runtime, windowing and the 200 KB entry-chunk budget (a real Vite build); Playwright (`e2e/publish-gate.spec.ts`) for the yellow-button gate, axe on the fixed page, rollback and `/health`.
- Run: `npm ci`, `npm test` (unit tests, build, then e2e; first run `npx playwright install chromium`), `npm start` (port `$PORT`, default 8080).
- Limits: one page of at most 40 components, a fixed planning vocabulary, no persistence (state is per browser tab and resets on reload), and a single app whose history is shown in the versions screen; the gallery rows are generated data and open nothing.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
