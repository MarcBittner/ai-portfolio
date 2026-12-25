# Plain-English UI Checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plain-english-ui-checker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Playwright](https://img.shields.io/badge/Playwright-2EAD33?logo=playwright&logoColor=white)](https://playwright.dev/)

Browser tests often break when a button is renamed.
Here you write what should work in plain English. The app does it in a real browser, saves
the steps, and tries to repair them when the page changes.

**Live demo: [plain-english-ui-checker.demo.tanglement.ai](https://plain-english-ui-checker.demo.tanglement.ai)**

The shop it tests, its products and its sign-in are invented.

![A finished run with its steps, screenshots and repairs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plain-english-ui-checker/docs/main.webp)

## Try it

1. On **Run**, press **1. Run it on the original page**. The browser adds a mug, opens the cart and checks the total, with a screenshot for each step.
2. Press **2. Run it again (plan from cache)**. The counters show zero page reads and zero decisions.
3. Press **3. Labels renamed: watch it heal**. The shop now says "Buy" and "Basket". The run passes, and the repairs are listed under **Repairs recorded**.
4. Press **4. Controls moved into a menu**. The app opens the menu and rebuilds the rest of the plan.
5. Open **Eval** and press **Run the eval**. A table compares a fresh plan, a replay, and a replay with repair.

## What it does

| Part | What it does |
|---|---|
| Run | Runs your goal on one of 4 versions of the shop, with pause, step and resume |
| Plan cache | Shows the saved steps and repairs for each goal, and can clear them |
| Eval | Runs 3 sample goals on the 4 page versions, plus a wrong-total goal on each |

To write your own goal, open **Choose your own goal, page version and options**. It reads a fixed set of step shapes, such as add, open, type, search, submit and check. A goal needs a check step.

## How the AI is kept honest

By default, offline rules pick each control and no model is called. With a model gateway set up, you can choose it under **Who picks the control**.

- **Code decides pass or fail.** The goal reader turns a check into an expected text, and code looks for it in one line of page text. A short value can match inside a longer one. A saved goal that differs only in case or spacing replays the old check.
- **A model only picks a number.** It gets the list of controls and answers with one. A number that is not on the list, or a text box where a button is wanted, is dropped and the rules choose instead. A wrong control of the right kind is still accepted.
- **Saved selectors are checked before use.** A stored selector is reused when it finds one visible control whose name is still close enough. A repaired plan that passes replaces the saved one.
- **The test browser is pointed at the sample shop.** Its page requests go through only to the local address and paths beginning `/target`. WebSockets and the port are not checked.

![The eval table comparing replay with and without repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plain-english-ui-checker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Your browser] --> S[Node HTTP server]
  S --> A[Agent loop]
  A --> C[(Plan cache, JSON file)]
  A --> P[Playwright, headless Chromium]
  P --> T[Sample shop page]
  A -.optional.-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | Node's built-in `node:http` |
| Browser | Playwright with Chromium |
| Storage | One JSON file for the plan cache |
| Model | A gateway set by `LLM_GATEWAY_URL`, off by default |
| Tests | Node's built-in test runner |

## Run it

Needs Node.js (the Dockerfile uses 20).

```bash
cd projects/plain-english-ui-checker
npm ci
npx playwright install chromium
npm test
npm run build
npm start
```

Then open `http://127.0.0.1:8080`. `npm run eval` rewrites `eval-report.md`.

## Technical details

- **Healing tiers:** `locator-drift`, `renamed` and `replanned`.
- **Matching:** mostly word overlap, treating pairs such as cart and basket as one word. A submit step takes the only visible submit button. A step with no product named tries controls outside product cards first. A tie between the two best fails the step.
- **Eval:** the saved [eval report](eval-report.md) shows 12 of 12 for a fresh plan, 4 of 12 for replay without repair, and 12 of 12 with repair. The gate also requires each wrong-total run to fail.
- **Limits:** each click or fill waits at most 2500 ms, so a very slow machine can fail a step that normally passes. The server keeps the last 30 runs in memory.
- **Privacy:** there are no accounts. The plan cache is shared by all visitors of one server, so they can see each other's goal text and clear it. The gateway, if chosen, receives the step, the control list and the visitor's address.
- **Data:** the cache file sits under `DATA_DIR` (`/tmp` by default) unless `CACHE_FILE` names another.
