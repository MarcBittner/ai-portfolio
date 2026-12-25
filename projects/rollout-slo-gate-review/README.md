# Rollout SLO gate and incident review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rollout-slo-gate-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

When errors rise, the person on call has to know whether to wake someone, which change did
it and whether to undo it. This app answers those questions from invented measurements, and
drafts the written review that follows. A person approves any action, and the action is only
simulated.

**Live demo: [rollout-slo-gate-review.demo.tanglement.ai](https://rollout-slo-gate-review.demo.tanglement.ai)**

The service, its traffic and its changes are invented.

![A bad canary with its burn rates and the change that was blamed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollout-slo-gate-review/docs/main.webp)

## Try it

1. Open the page, where a bad canary is already analysed. In the burn table the fast burn rule fires.
2. Read "Which change?": the sync just before the trouble began is blamed, and the other changes show why not. Press **2. Approve the rollback**.
3. Press **3. Seven-minute blip: no page**. The short window is over the limit and the long one is not, so there is nothing to approve.
4. Press **4. Slow leak: a ticket, not a page**. A settings change made a day and a half earlier is blamed.
5. Press **5. Write the review**. The page says whether a model or the fixed text wrote it.

A canary is a new version running on a small share of traffic. A burn rate says how fast
errors are using up the month's allowance.

## Screens

| Screen | What it does |
|---|---|
| Incident desk | Charts, the burn table, the changes, the rollout decision, the proposed action and the review |
| Eval | Scores on 19 generated cases with known answers |

## How the AI is kept honest

- **The model only writes the review.** Code decides the alert, the blame and the rollout, and the page labels who wrote the text. Limit: a model draft can still be wrong.
- **A page needs two windows.** A rule fires when both its long and its short window are over the limit. Limit: a large enough short spike still pages.
- **A later change is not blamed.** A change made more than one minute after the estimated start scores zero. Limit: the start time is itself an estimate.
- **Approval runs nothing.** A click writes a simulated effect to an audit list. Limit: there is no sign-in, so a visitor can approve.

![A slow leak that becomes a ticket, with its review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rollout-slo-gate-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go HTTP server]
  S --> A[burn: alert rules]
  S --> C[correlate: rank changes]
  S --> G[gate: canary test]
  A --> R[review: facts and fixed text]
  C --> R
  G --> R
  R --> L[llm: draft and check]
  L --> M[model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library only, with the page built into the binary |
| Screen | One HTML page with its own script and drawn charts |
| Model | A chat completion endpoint when set, otherwise fixed text |
| Tests | Go tests and an evaluation that fails on a wrong answer |

## Run it

Needs Go 1.22 or newer and a C compiler for the race detector. Run from this folder.

```bash
./run.sh test
./run.sh eval
./run.sh serve   # http://localhost:8080
```

## Technical details

- **Alert rules:** 14.4 times the normal rate over 60 and 5 minutes pages, as does 6 times over 6 hours and 30 minutes. 1 times over 3 days and 6 hours opens a ticket. The target is 99.9% over 30 days.
- **Rollout test:** canary errors are compared with the other pods over the last 14 minutes. A score of 3 rolls back, 1.5 holds, and fewer than 300 canary requests also holds. With no canary in progress and a page, the advice is to revert.
- **Model:** set `LLM_GATEWAY_URL` to add one. The app sends the facts to `/v1/chat/completions` there, with no model name and no key.
- **Cache:** a review written by a model is kept in memory and shown to later visitors.
- **Privacy:** the facts are invented. The audit list is shared and lost on restart.
- **Not included:** real telemetry, a cluster connection and running any action.
