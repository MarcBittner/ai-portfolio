# ui-component-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ui-component-release-gate-demo.tanglement.dev

![release gate holding a candidate with an unnamed button](docs/screenshot.png)

A web team shares one set of buttons and form fields across many screens, so one careless change can lock out people who use a screen reader, everywhere at once. This page audits each component for accessibility, measures how fast the page feels, and holds a release that would break something. The components and checkout data are invented.

## Try it

1. On tab **1. Components**, under `Button: icon-only`, press **Audit component** and then **Audit broken variant**. The broken one reports `button-name`.
2. Open tab **2. Pipeline** to read the report from the build that produced the page.
3. On tab **3. Vitals and traces**, press **Run baseline build**, then **Run regressed build**. The regressed click response is far slower and shows **regression**.
4. On tab **4. Release gate**, press **Run release gate**: **Release: ship**.
5. Tick **Button: icon-only: use the hand-written version** and run it again: **Release: hold**.

## Why it is built this way

- The component types require a label or visible text, so the most common mistake does not compile.
- The audit runs in your own browser with axe-core, because colour contrast can only be checked on a real layout.
- The image is only built if lint, format, type check, tests, build and size budget all pass.

## Technical details

- TypeScript, React and Vite, served by a small Node server.
- web-vitals measures LCP, CLS, INP and TTFB; the lab uses `PerformanceObserver`. The layout shift figure depends on your window height.
- `npm run ci` runs ESLint, Prettier, the type check, Vitest, the build and a 90 kB compressed size budget.
- Tests (Vitest) cover the gate decision, percentile and budget logic, axe checks on good and broken components, and keyboard behaviour.
- Not included: the Playwright test in `e2e/` is run by hand, not in the image build or CI. Measurements are kept in memory.

```sh
docker build -t ui-component-release-gate . && docker run -p 8080:8080 ui-component-release-gate
```
