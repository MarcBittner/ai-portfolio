# Biomarker change gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://biomarker-change-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

A home-testing service turns lab values into results that customers read. Engineers and
coding agents keep changing that code, and a wrong unit becomes a wrong result. This demo
takes a change from a written spec through checks, review and a small trial release.

**Live demo: [biomarker-change-gate.demo.tanglement.ai](https://biomarker-change-gate.demo.tanglement.ai)**

All data is invented, and the agent's code drafts are written in advance.

![A change blocked by a failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biomarker-change-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**, since visitors share one state, and set **Acting as** to the first name. With **CHG-101** selected, press **Run checks**. The unit conversion is wrong: a high hs-CRP value reads 0.05, in range.
2. Press **Get agent revision**, **Run checks**, **Approve**, then **Release to canary**. It reads "Healthy, now live."
3. Select **CHG-102** and press **Run checks**, **Approve**, **Release to canary**. Checks passed, but the canary rolls back: some uploads spell the unit in lower case.
4. Select **CHG-104** and press **Run checks**. A table shows past results that would newly read high. Press **Approve**: it is refused, because the name under **Acting as** wrote the change.
5. Under **Acting as**, pick the second name and press **Approve**. Pick the first name again and press the "Grant" button that lights up in the Team table. Pick the third name, press **Approve**, then **Release to canary**.

## What it does

| Part of the page | What it shows |
|---|---|
| Changes | Four proposed changes and the stage each is at |
| Change detail | The spec, code change, checks, replay of past readings, review and canary |
| Team | Who owns the unreleased changes, who can review and who has clinical sign-off |
| Audit log | Recent actions and sign-off grants |

## Why it is built this way

- **The review rule follows the effect.** Past readings are replayed through the change. If a result would change, it needs at least two approvals, and one approver must hold clinical sign-off when the last approval arrives. Limit: the history is invented and holds no uploads in the new units.
- **The author of a change cannot approve it.** For agent code, the author is the person who prompted it. Limit: there is no sign-in, so "Acting as" is whatever the visitor picks.
- **A canary runs after the checks.** It rolls back when too many rows the change was meant to read come out unreadable. Limit: it does not catch a value that is read but converted wrongly.
- **A release sends other open changes back to checks.** What they were checked against has moved. Limit: their earlier approvals are cleared, so people review again.
- **Sign-off is earned by shadowing.** A person without it counts reviews of result-changing work, and after three the lead can grant it. Limit: a learner's approval also counts as one of the two.

![The team table and a released change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biomarker-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[Express server]
  A --> G[Gate: checks, review, canary]
  G --> C[Changes and their test cases]
  G --> R[Results pipeline]
  R --> H[Invented past readings and canary batch]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React with TypeScript, bundled by esbuild |
| Server | TypeScript on Express |
| Pipeline | Unit conversion, range flags and duplicate handling in TypeScript |
| Tests | `node:test` run through tsx |

## Run it

Needs Node.js 22 or later.

```bash
cd projects/biomarker-change-gate
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Gate:** the server holds the stage of each change and refuses an action taken at the wrong stage.
- **State:** kept in memory, reset on restart or with "Reset sample data", and shared by visitors.
- **Canary rule:** a rollback needs unreadable rows from the change's own trial uploads and more than 1% of the batch unreadable.
- **Data:** four changes, four engineers and readings for four markers, mostly generated. The ranges are illustrative, not clinical.
- **Tests:** `tests/gate.test.ts` covers the blocked conversion, the approval rules, the rollback and its fix, and releasing the changes in two orders.
- **Not included:** a git or CI server, sign-in, saved storage, real lab feeds or a language model.
