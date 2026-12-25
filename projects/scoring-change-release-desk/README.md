# Scoring change release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://scoring-change-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A learning platform lets a coding agent propose changes to how homework is scored, and a careless
change moves grades in ways nobody meant. This desk runs the old and new scoring on the same
answers, shows whose grade moves and releases an approved change one stage at a time.

**Live demo: [scoring-change-release-desk-demo.tanglement.dev](https://scoring-change-release-desk-demo.tanglement.dev)**

The assignment, students and agent proposals are invented. Visitors share one state.

![A draft change blocked by a failing check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scoring-change-release-desk/docs/main.webp)

## Try it

1. Press **Reset demo**. Stay on **Partial credit on select-all questions**, which is marked **Checks failing**.
2. Under **Answer it as a student**, tick all five boxes and press **Score both ways**. Today the answer scores 0. With the change it scores 3 of 3.
3. Press **Partial credit, revised: wrong picks subtract**. The checks pass, and a table shows how many students in each section get a different score.
4. Type at least 20 characters under **What did you check?** and press **Approve change**.
5. Press **Release to next stage**. Section A now shows **New** under **Rule in use**. Press **Roll back** to undo it.

## What it does

| Part | What it does |
|---|---|
| Proposed changes | Three prepared changes, each with the request, the agent's summary and its status |
| Checks | Pass or fail, with one counterexample for a failure |
| Whose score moves | Students changed per section, with examples of old and new totals |
| Review and release | A written note, then three stages and a rollback, with a short log |
| Answer it as a student | Scores one answer under both rules |
| Rule code | Today's rule beside the proposed one |

## Why it is built this way

- **The checks try each set of ticks on select-all questions.** An agent's "all existing tests pass" says nothing about answers no test tried. The limit: number answers get only six sample strings, and repeated ticks sent through the API are not tried.
- **A failing check blocks approval.** The server runs the checks again and refuses. The limit: it blocks what the checks look for and nothing else.
- **A passing change still needs a written note.** Checks do not decide whether a grade change is fair. The limit: only the length is checked, and there is no sign-in.
- **The code shown is printed from the loaded functions.** It is not a copy typed into the page. The limit: you see the compiled JavaScript, not the TypeScript source.
- **Release goes by class section.** The first stage is one section of 30 students, then two, then four. The limit: this demo marks the stage and does not send grades anywhere.

![The revised change released to the first section](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scoring-change-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node HTTP server]
  S --> D[Release desk]
  D --> C[Checks]
  D --> R[Scoring rules]
  C --> R
  D --> A[120 sample submissions]
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript |
| Server | Node 22 built-in HTTP server |
| Page | React 18, built with Vite 5 |
| Tests | Node test runner |

## Run it

Needs Node 22.

```sh
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Scoring:** rules are pure functions in `src/rules.ts`. Checks, release stages and the grade comparison are in `src/desk.ts`.
- **One change at a time:** a second change to the same question type cannot be approved until the first is rolled back.
- **Data:** 120 generated submissions for four questions. State is in memory and resets on restart.
- **API:** `GET /api/state`, `POST /api/reset`, `POST /api/changes/<id>/preview`, `approve`, `advance` and `rollback`, and `GET /health`.
- **Tests:** the failing draft, the approval gate, staged release, rollback and the API.
- **Not included:** a live coding agent, sign-in and a database.
