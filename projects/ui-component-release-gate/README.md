# A release gate for shared buttons and form fields

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ui-component-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=000)](https://react.dev)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev)

A web team shares one set of buttons and form fields across many screens, so one careless change
can shut out people who use a screen reader. This app checks its buttons and fields for accessibility,
measures how fast the page responds, and holds a release that fails the check.

**Live demo: [ui-component-release-gate-demo.tanglement.dev](https://ui-component-release-gate-demo.tanglement.dev)**

The components and the checkout form are invented.

![The release gate holding a release because an icon button has no name](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ui-component-release-gate/docs/main.webp)

## Try it

1. On **1. Components**, under "Button: icon-only", press **Audit component** and then **Audit broken variant**. The broken one reports button-name.
2. Open **2. Pipeline** to read the report from the build that produced the page.
3. On **3. Vitals and traces**, press **Run baseline build**, then **Run regressed build**. The click response of the regressed one is far slower and shows regression.
4. On **4. Release gate**, press **Run release gate**. The result is "Release: ship".
5. Tick "Button: icon-only: use the hand-written version" and press **Run release gate** again. The result is "Release: hold".

## Screens

| Screen | What it does |
|---|---|
| 1. Components | Three buttons and fields, each with a good and a broken version to audit, and a dialog |
| 2. Pipeline | The build's stages and the sizes of the built script and style files |
| 3. Vitals and traces | Page timing, a slow and a fast checkout form, and a list of timed spans |
| 4. Release gate | Swaps in broken versions and decides ship or hold |

## Why it is built this way

- **A button with neither text nor a label does not compile.** The component's property types ask for one of the two. Limit: an empty label or empty content still compiles.
- **The audit runs in your browser.** It uses axe-core on the drawn components, so colour contrast can be checked. Limit: axe-core finds only the problems it has rules for.
- **One violation holds the release.** The gate audits the three components listed on its screen. Limit: the dialog is not among them, and timing results do not change the verdict.
- **The image build stops on a failed stage.** Lint, format check, type check, tests, build and a 90 kB size budget run before the image is made. Limit: the browser test in `e2e/` is not among them.

![A slower build marked as a regression against the budget](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ui-component-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Lint, types, tests, size] --> I[Docker image and build report]
  B[Browser app] --> A[axe-core audit] --> G[Ship or hold]
  B -->|timing values| N[Node server]
  N -->|75th percentile| B
  I --> N
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| Server | Node's built-in web server |
| Checks | axe-core, web-vitals, ESLint, Prettier |
| Tests | Vitest and Testing Library |

## Run it

Needs Node 22.

```bash
cd projects/ui-component-release-gate
npm ci
npm run ci   # lint, types, tests, build and size budget
npm start    # http://localhost:8080
```

## Technical details

- **Timing:** web-vitals reports the page's own load and input times. The two checkout builds are measured with the browser's performance observer.
- **Budgets:** 2500 ms for largest content paint, 0.1 for layout shift, 200 ms for interaction delay and 800 ms for first byte, judged at the 75th percentile.
- **Limits:** the layout shift of the regressed form depends on the window and can stay inside its budget.
- **Data:** timing values are kept in server memory, at most 2,000, shared by all visitors. **Clear collected data** empties them for everyone.
- **Privacy:** there is no sign-in. Each value holds a page name, a metric, a number and which build.
- **Tests:** they cover the gate decision, the percentile and budget rules, audits of good and broken components, and keyboard behaviour of the tabs and dialog.
