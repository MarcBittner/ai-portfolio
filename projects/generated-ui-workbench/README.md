# generated-ui-workbench

![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)
![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=000)
![Zustand](https://img.shields.io/badge/state-Zustand-433e38)
![React Query](https://img.shields.io/badge/data-React%20Query-ff4154)
![Vite](https://img.shields.io/badge/build-Vite-646cff?logo=vite&logoColor=fff)

The front end for a product where an agent writes the UI. You describe a screen in plain language, the agent produces a component tree, and this app is the part that decides whether that tree is allowed to reach a user: every node is checked against the design system, rendered by one typed React renderer, audited for accessibility, and only then can it be published.

**Live:** https://generated-ui-workbench.demo.tanglement.ai (always on, no signup, sample data only).

## Try this (about three minutes)

1. Press the first guided prompt (the sign-up form). The agent step log says what it inserted, the preview renders it, and the **Generated TSX** tab shows the same tree as code.
2. Press **Make the button yellow**. The design system allows `warning`, so the edit is applied, but the **Accessibility gate** tab shows a contrast finding (white on amber is 2.15:1, WCAG AA needs 4.5:1) and **Publish** is disabled.
3. Press **Make the button red**. Red is not a design-system tone, so the step is shown as *blocked* with the reason and the page does not change.
4. Press **Add a delete icon button**, then **Apply fix** on the two findings. The fixes are ordinary edits that go through the same checks. **Publish** turns on.
5. Press **Add a carousel**. There is no such component in the library, so it is blocked rather than rendered.
6. Press **Add a products table**, then **Undo**, then add it again. Open **Data layer**: one network fetch, and the second table was served from the React Query cache.
7. Open **Performance** and compare rendering 5,000 rows against windowing them (about 14 row elements in the DOM).

## Why it is built this way

- **The agent proposes, code decides.** Agent output is data (insert a node, set a prop), never code that runs. Each operation is validated against a registry of components, props, allowed values and allowed nesting before it touches the page, so a model that invents a component or a colour cannot put it on screen.
- **Accessibility is a gate, not a report.** Missing button names, unlabelled fields, heading jumps, uncaptioned tables and low contrast stop publishing, and each finding carries a fix that is itself a checked operation.
- **One renderer, one library.** Generated pages use the same typed components a hand-written screen would, so styling, behaviour and tests live in one place.
- **Server state is not UI state.** Zustand holds the page, history and undo. React Query owns the product data with a stale time and a visible cache count.
- **Large lists are windowed.** The measurement is taken in the browser on your machine, so the numbers are yours.
- **The planner is offline rules.** No model call is made in this demo, and the page says so. The validator and audit do not depend on who proposed the edits.

## Technical details

- Stack: React 18, TypeScript (strict), Vite, Zustand, TanStack Query, Vitest and Testing Library; a small Node server serves the build, `/health` and `/api/products`.
- `web/core/`: `schema.ts` (component registry and design tokens), `validate.ts` and `ops.ts` (checked operations), `planner.ts` (rules), `audit.ts` (WCAG contrast ratio and rules), `codegen.ts` (tree to TSX), `window.ts` (list windowing).
- `web/store.ts`: Zustand store with history; `web/api.ts`: query hook and fetch/cache counters; `web/PerfLab.tsx`: render-all vs windowed.
- Tests: `web/tests/` cover the validator (unknown component, bad value, nesting, size, markup), the planner, the audit and its fixes, windowing bounds, and the app through Testing Library (publish gate, blocked step, undo, query cache).
- Run: `npm install`, `npm test`, `npm run build`, `npm start` (port `$PORT`, default 8080).
- Limits: the planner understands a fixed vocabulary; one page, no persistence; state is per browser tab.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
