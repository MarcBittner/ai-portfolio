# Agent report workspace

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-repeat-studio-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

A written report that reads a little differently each time is hard to trust. Here four
agents write a short sales summary, and it is marked published only after fixed checks
against the figures pass.

**Live demo: [agent-repeat-studio-demo.tanglement.dev](https://agent-repeat-studio-demo.tanglement.dev)**

The sales data is invented. The live demo uses a simulated writer that makes mistakes on purpose.

![The agents handing work to each other and the checked report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-report-repeatability-studio/docs/main.webp)

## Try it

1. Press **Run agents** with the goal and seed as they are. The handoffs appear one by one. The first draft fails two checks and the second passes.
2. Press a figure in the report to find its cell in the table.
3. Under Teach the workspace, choose **Lead with the total** and press **Remember this**. Run again, and your rule appears among the checks.
4. Press **Run 10 times** to see how many seeds publish and on which draft.
5. Press **Run eval suite** to compare a single draft with the repair loop.

## What it does

| Part | What it does |
|---|---|
| Planner | States the goal as a metric and a grouping |
| Analyst | Adds up the table with code |
| Writer | Writes the summary, and rewrites it when a check fails |
| Checker | Tests figures, rows, causes and your rules |
| Teach the workspace | Stores feedback as one of four rules |
| Release gate | Scores all three goals on 40 seeds |

## How the AI is kept honest

- **Code builds the table first.** The writer gets the finished figures. Limit: a writer can still misquote it, which is what the checks are for.
- **Figures are checked against the table.** The checker looks up most figures written in digits, using the named row where a sentence has one. Limit: it is a simple lookup. A right number in the wrong place or with the wrong sign can pass, as can numbers written as words.
- **A failing draft is held.** The writer gets two repairs. If a check still fails, the report is marked held. Limit: the text of a held draft is still shown.
- **The order of agents is code.** Only the writer can be a model. Limit: these agents are steps in one program, not separate services.
- **The gate sets a bar.** It says ship when at least 90% of runs publish with repair and repair beats a single draft. Limit: it scores the simulated writer only.

![A draft held because a rule still fails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-report-repeatability-studio/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Express server]
  S --> P[Planner]
  P --> A[Analyst]
  A --> W[Writer]
  W --> C[Checker]
  C -->|failed check| W
  C --> R[Published or held]
  M[Model endpoint, optional] --> W
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| Server | Express, sending events as the run goes |
| Writer | Simulated, or a chat completions endpoint |
| Storage | Rules in memory |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080. To use a model, set `LLM_BASE_URL` and `LLM_MODEL`, and `LLM_API_KEY` if your endpoint needs one.

## Technical details

- **Model use:** a model writes only for **Run agents**. The repeat runs and the eval suite use the simulated writer, so visitors cannot spend model budget there. If a model call fails, the simulated writer takes over and the handoff list says so.
- **Causes and hype:** both checks look for a short list of words.
- **Privacy:** there is no sign-in. Rules are kept under an id the page sends, for up to 500 ids, and a restart clears them.
- **Data:** the sales rows come from a fixed formula, so each run reads the same source.
- **Tests:** they cover the table, the checks, the repair loop and the gate.
- **Not included:** no real sales data, no database and no export.
