# ui-component-release-gate

![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)
![React](https://img.shields.io/badge/React-18-61dafb?logo=react&logoColor=000)
![Vite](https://img.shields.io/badge/build-Vite-646cff?logo=vite&logoColor=fff)
![Vitest](https://img.shields.io/badge/tests-Vitest-6e9f18)
![axe-core](https://img.shields.io/badge/a11y-axe--core-8a2be2)

A front end for an insurance-style product team that wants four things at once: a small set of reusable, accessible components; a build pipeline that refuses to ship anything that breaks them; real measurements of how fast and how stable the result feels to people using it, and a release gate that holds any change that breaks a shared component.

**Live:** https://ui-component-release-gate-demo.tanglement.dev (no signup, nothing stored but anonymous timing numbers).

## Try this (about three minutes)

1. **1. Components.** In the first card press **Audit broken variant**. axe-core runs in your browser on a hand-written icon button and reports `button-name`. Press **Audit component** to see the shared `Button` pass; its types make a name mandatory. Do the same for the text field and the colour contrast card (that check needs a real browser layout, so it only works live). Open the dialog and try Tab and Escape.
2. **2. Pipeline.** The table is the report of the build that produced this page: lint, format check, type check, unit tests, build, and a gzip bundle budget. The image only exists if all of them passed. The accessibility engine is a lazy chunk and is not counted against the budget.
3. **3. Vitals and traces.** The top table shows your own Core Web Vitals from the web-vitals library. Press **Run baseline build**, then **Run regressed build** twice. The regressed build blocks the main thread on click (slow interaction) and inserts banners above the form without reserving space (layout shift). The p75 table flips those rows to _regression_ against the standard budgets (CLS 0.1, interaction 200 ms). The spans table lists the requests this tab made, with the server's own timing next to the browser's.

4. **Release gate.** The release candidate is every shared component at once. Tick one to swap in a hand-written replacement, as a rushed pull request might, and press **Run release gate**: axe-core audits each component in your browser, the table names the rule that failed, and one violation turns the release from ship to hold.

## Why it is built this way

- **Accessibility is in the component contract.** A button must have text or a `label`, a field must have a label, and the dialog manages focus. The catalogue then proves it with axe-core instead of trusting the author, and shows what the same screen looks like written by hand.
- **The pipeline is the product's gatekeeper.** Lint (with accessibility rules), Prettier, TypeScript, Vitest and the bundle budget run in one script that stops at the first failure and writes the report this page shows.
- **Performance is measured where it happens.** Real browsers report the numbers; the server only stores them and computes p75 per route and build, which is what the budget is judged on. Spans are also written with `performance.measure` so they appear in browser dev tools.
- **No invented data.** The only fixtures are the sample form and the two deliberately regressed behaviours, and both are labelled as such.

## Technical details

- React 18 and TypeScript (strict) on Vite; a small dependency-free Node server (`src/main.ts`) serves the build, `GET /health`, `POST /api/rum`, `GET /api/rum/summary`, `GET /api/build-report` and adds a `Server-Timing` header.
- Components live in `web/ds` (Button, TextField, Tabs with roving tabindex, Dialog with focus trap); stories in `web/stories.tsx`.
- Metrics: web-vitals for LCP, CLS, INP and TTFB of the page; `PerformanceObserver` (`layout-shift`, `event`) for the lab, so the lab does not depend on page-level finalisation rules. CLS from the lab depends on your viewport height; shifts outside it are not counted.
- Beacons are validated and capped (2,000 in memory, reset button); `src/rum.ts` holds the percentile and budget logic with tests.
- `npm run ci` runs `scripts/ci-report.mjs`: eslint (typescript-eslint, jsx-a11y), `prettier --check`, `tsc` for server and web, `vitest`, `vite build`, gzip budget of 90 kB for the initial bundle. The Dockerfile runs it, so a failing stage fails the image.
- `web/gate.ts` holds the ship/hold decision (unit tested); `e2e/guided.spec.ts` is a Playwright test of the guided path (`BASE_URL=... npm run e2e` against a running build; browsers are not installed in the image).
- Tests: `web/tests` (percentile and gate logic, beacon validation, axe checks on good and broken stories, tab and dialog keyboard behaviour).
- Not included: the Playwright test is not part of the image build or this repo's CI; it is run by hand against the live page.
