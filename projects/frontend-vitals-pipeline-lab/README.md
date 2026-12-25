# Frontend vitals and pipeline lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://frontend-vitals-pipeline-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A team that ships web screens wants them usable by people on keyboards and screen
readers, and quick and steady on screen. This app shows shared parts checked for
accessibility, the build checks behind the page, and a slow, jumpy form being measured.

**Live demo: [frontend-vitals-pipeline-lab-demo.tanglement.ai](https://frontend-vitals-pipeline-lab-demo.tanglement.ai)**

The checkout form and its order are invented. The timings are measured in your browser.

![The component catalogue with an accessibility finding on a broken button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/frontend-vitals-pipeline-lab/docs/main.webp)

## Try it

1. On **1. Components**, in the first card press **Audit broken variant**. You see a button-name finding. Press **Audit component** and it reports 0 violations.
2. Press **Open dialog**. Focus lands in **Quote name**, Tab from the last button returns to it, and Escape closes the box.
3. Open **2. Pipeline** and read **Pipeline stages** and **Bundle budget**.
4. Open **3. Vitals and traces**. Press **Run baseline build**, wait two seconds, then press **Run regressed build**. Read **Collected p75 against the budget**, where a row reads "within budget" or "regression". Whether the CLS row fails depends on your window size and scroll position.

## Screens

| Screen               | What it does                                                                                                  |
| -------------------- | ------------------------------------------------------------------------------------------------------------- |
| 1. Components        | Runs axe-core on an icon button, a text field and a contrast case, each with a broken variant; opens a dialog |
| 2. Pipeline          | Shows the report file written by the build script: stages, last output and bundle sizes                       |
| 3. Vitals and traces | Shows your page timings, two form builds to run, the collected results and recent trace spans                 |

## Why it is built this way

- **The shared parts ask for a name in their types.** A `TextField` needs a `label`, and a `Button` written with no content needs one too, or the type check fails. The limit: an empty label, an icon or content that draws nothing still passes.
- **The catalogue checks what is rendered.** Each card runs axe-core in your browser on the component as drawn. The limit: the dialog and the tabs have no audit button, and unit tests skip the contrast rule.
- **The Docker image is built only if the checks pass.** The image build runs `npm run ci`: ESLint, Prettier, type check, Vitest, build, then a 90 kB gzip budget. The first failure stops it. The limit: the budget leaves out the axe-core chunk, and there are no end-to-end browser tests.
- **The server does the percentile sums.** The browser posts page timings and lab results, the server groups them by route, build and metric, and compares the 75th percentile with the budget. The limit: anyone can post or clear results, and they are lost on restart.

The lab watches layout shifts and click delay through `PerformanceObserver`. A browser without those entry types would report zero, which reads as within budget.

![The collected results after a baseline run and a regressed run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/frontend-vitals-pipeline-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React app in the browser] -->|POST /api/rum| S[Node server]
  S -->|GET /api/rum/summary| B
  C[npm run ci] -->|build-report.json| S
  S -->|GET /api/build-report| B
```

## Stack

| Layer         | Choice                                                   |
| ------------- | -------------------------------------------------------- |
| Front end     | TypeScript, React 18, Vite                               |
| Measurements  | web-vitals, `PerformanceObserver`, `performance.measure` |
| Accessibility | axe-core                                                 |
| Server        | Node `http` module, results held in memory               |
| Checks        | Vitest, ESLint, Prettier, Docker build                   |

## Run it

Tried with Node 22.

```bash
cd projects/frontend-vitals-pipeline-lab
npm ci
npm run ci
npm start
```

Then open http://localhost:8080. Once its first five stages pass, `npm run ci` also writes the report that the Pipeline screen shows.

## Technical details

- **Privacy:** a posted result holds a route name, a metric, a number and the build. No accounts or cookies are set by the app.
- **Limits:** the server keeps the last 2,000 results. It answers 400 to an unknown metric, an unknown build or a route longer than 40 characters. A route containing `|` is accepted, and it can garble the summary or stop the server.
- **Budgets:** LCP 2500 ms, CLS 0.1, INP 200 ms, TTFB 800 ms.
- **Page timings:** LCP, CLS, INP and TTFB of your own visit come from web-vitals.
- **Tests:** percentile and pass or fail logic, result validation, axe checks on the button and field variants, and keyboard behaviour of tabs and dialog.
- **Not included:** stored history, rate limits or alerting.
