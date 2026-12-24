# Where may a coding agent merge without a person?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-merge-rights-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript 6](https://img.shields.io/badge/TypeScript-6-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Vite 8](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![Vitest](https://img.shields.io/badge/Vitest-6E9F18?logo=vitest&logoColor=white)](https://vitest.dev/)

A platform team wants coding agents to do more of the work. The fear is a change that passes
every test, merges at night, and leaves callers on hold because nobody tested the timeout.
This tool finds the parts of a repository where the tests would notice such a mistake. Only
there may agents merge alone.

**Live demo: [agent-merge-rights-demo.tanglement.dev](https://agent-merge-rights-demo.tanglement.dev)**

The sample repository, a platform that answers phone calls, and its merge history are invented.

![The rights of seven parts, with the worst mistake the tests did not notice in each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-merge-rights/docs/main.webp)

## Try it

1. Press **Show me the wrong change that got through**, then **Run all tests on it**. A transfer timeout of 20 seconds became 200. All tests pass, and every line of the file is covered.
2. Press **Use the stored test**. It passes on the correct code and fails on the wrong change. Then press **Measure again**: in `call-transfer` agents may now merge, and the share of covered merge requests goes from 11 % to 26 %.
3. Open **Merge requests** and press **Run the gate** on each of the five. One merges, one is blocked because its edited tests notice less, and three wait for a person.
4. Open **Rights** and press **Make one test flaky**. The test is named and `webhooks` loses its right. **Fix it with the stored patch** brings it back.

## Screens

| Screen | What it does |
|---|---|
| Rights | For each part: wrong changes caught, share of merge requests, the right, and the worst change that got through |
| Wrong change | One mistake, the tests run on it, and the missing test from you, a model or the store |
| Merge requests | The gate on five requests by an agent |
| Take it with you | The rights file, code owner rules, the GitLab CI job and the next five tests |
| Your repository | The two files to download, or a Stryker report and a git log read in the tab |

## How the AI is kept honest

- **Coverage does not count.** In `reports` the tests run 100 % of the lines and notice 4 of 96 wrong changes. Limit: a kind of mistake the engine does not make stays unseen.
- **Few tries prove little.** A part needs 30 wrong changes, and the lower end of the 95 % interval above 80 %. So 6 of 6 is too little to judge. Limit: 80 % is a starting value that a person can edit.
- **Weaker tests are blocked.** The old code is measured with the old tests and with the edited ones. A mistake that was caught before and is not now blocks the request. Limit: deleting code together with its tests is blocked too.
- **Rights come from the target branch.** CI, infrastructure, secrets, payments and the rights file wait for a person. Limit: an agent that works under a person's login is not recognised.
- **Running decides, not the model.** A suggested test has to pass on the correct code and fail on the wrong change. Limit: it then notices that one mistake, which does not make the requirement right.

![A request that made a test accept more is blocked, with the mistakes it would hide](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-merge-rights/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Code and tests] --> E[Engine: one build, every wrong change behind a switch]
  E --> W[Workers run the tests that reach each change]
  S[Stryker report] --> R
  W --> R[Rights for each part]
  H[Merge history] --> R
  R --> G[Gate in GitLab CI]
  M[Merge request] --> G
  G --> D[Merge, wait for a person, or blocked]
```

## Stack

| Layer | Choice |
|---|---|
| Engine and gate | TypeScript in strict mode, the TypeScript compiler API |
| Page | React, Vite, Web Workers |
| Command and server | Node 24 |
| For large repositories | Stryker reports |
| Tests | Vitest, `gitlab-ci-local` |

## Run it

Needs Node 24.

```sh
npm ci
npm run build
npm start        # http://localhost:8080
npm test
```

On your own repository: put `cli.mjs` and `run-worker.mjs` from `dist/`, or from **Your repository** on the live page, into `tools/agent-merge-rights/`. Then run `cli.mjs rights --repo .` with Node. It writes the folder `agent-rights/`.

## Technical details

- **Privacy:** the sample code and the tests you write run in your browser, in workers that cannot reach the network. The server has no route that runs code. **Ask the model for a test** sends it the test file.
- **Speed:** each test runs only on the changes it reaches, quickest first. A hanging worker is replaced. On the sample that is about 1,100 test runs in place of 49,932.
- **Two engines:** the small one changes constants such as timeouts, and knows no fake timers, snapshots or DOM. Stryker runs your own setup but leaves numbers alone. On 379 changes that both make, the results agree. See `docs/COMPARED-WITH-STRYKER.md`.
- **Model:** `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it use the stored tests.
- **Metrics:** the gate writes `agent_gate_decisions_total` as Prometheus text for GitLab.
- **Limits:** it does not say that code is correct and does not check types. Python repositories are not supported yet.
