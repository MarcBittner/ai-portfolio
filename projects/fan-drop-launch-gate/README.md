# Check an artist drop before fans arrive

[![Live demo](https://img.shields.io/badge/live_demo-off-lightgrey)](https://fan-drop-launch-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node](https://img.shields.io/badge/Node-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

An artist announces a release and fans arrive within minutes. Before that, a team needs to know that the
data rules do not leak fan details and that the page holds the rush. This app tests both and says go or no-go.

**Live demo: [fan-drop-launch-gate.demo.tanglement.ai](https://fan-drop-launch-gate.demo.tanglement.ai)**

That demo is off today and forwards to this folder. All data is invented.

![Failing access tests for a pull request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fan-drop-launch-gate/docs/main.webp)

## Try it

Start it (see Run it) and open http://localhost:8080.

1. The leaderboard pull request is already tested: 2 of 20 tests fail, and one leaks email, city and birth date.
2. Press **Propose fixes (model)**. The page says who answered, lists the chosen fixes and shows the results.
3. Keep the album pre-save drop and press **Ask the model for a launch plan**. Compare the three columns.
4. Read the gate. If it says NO-GO, press **Use the code planner instead** and **Use the code tuner instead**.
5. Open the **Eval** tab to see the checks that run on code alone.

With no model configured, code answers both model buttons and the page says so.

## What it does

| Part | What it does |
|---|---|
| Pull requests | Three changes that break the rules, and the current main rules for reference |
| Access tests | 20 tests of who may read, list, create, edit and delete |
| Fix proposal | A model or code picks fixes from a catalog, and the tests run again |
| Launch plan | Edge cache time, counter shards and a write queue for three sizes of rush |
| Launch gate | GO when the repaired rules pass the tests and the plan holds the rush |
| Eval | Code checks of rules, capacity and gate |

## How the AI is kept honest

- **The model only picks fixes from a catalog.** Code takes fix ids from the text of the answer, even from a sentence that argues against one. It cannot write a new rule.
- **Tests require allowed actions as well as denied ones.** Denying everything fails them. The 20 tests are a sample: an action none of them tries is not checked.
- **A simulator grades the model's plan.** Cache time and shard count are clamped to set ranges, and the queue is on only for a JSON true. The limits are stated assumptions, not measurements of a real platform.
- **A failed model call is labelled.** When the call fails, code answers and the page says why. The plan column reads "Model's plan" even when code answered.

![A launch plan and the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fan-drop-launch-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Static page] -->|JSON| S[Node HTTP server]
  S --> R[Rules model and tests]
  S --> C[Capacity simulator]
  S -->|optional| M[Model gateway]
  R --> G[Gate]
  C --> G
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, `node:http`, no runtime packages |
| Page | Plain HTML, CSS and JavaScript |
| Rules | A small evaluator written for this demo |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | The Node test runner |

## Run it

Use Node 20. On Node 22, `npm test` fails because of how it names the test folder. No keys and no database.
From this folder:

```bash
npm ci
npm test
npm run eval
npm run build && npm start   # http://localhost:8080
```

## Technical details

- **Simulator:** the busiest moment is three times the average, 40% of fans pre-save and the origin takes 400 requests a second. A counter takes 1 write a second, or 100 behind the queue.
- **Code tuner:** it searches 640 plans for the cheapest passing one, and returns none when no plan passes.
- **Privacy:** with a gateway set, it gets the failing tests and fix catalog, or a description of the rush, plus a visitor id from the request headers or connection. The app has no sign-in.
- **Rules:** this is a model of access rules. It is not a real rules language or emulator.
- **Data:** the server stores none of your choices.
- **Not included:** real accounts, real traffic and real orders.
