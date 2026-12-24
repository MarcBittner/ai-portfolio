# Agent lane boundary planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-lane-boundary-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Coding agents open more changes than people can review. Many of those changes need a person only because the code is
tangled: they cross owners, need too much reading, or set off too many tests. This app replays recent changes over possible
refactors and picks the ones that save the most reviews in the days you have.

**Live demo: [agent-lane-boundary-planner-demo.tanglement.dev](https://agent-lane-boundary-planner-demo.tanglement.dev)**

The sample monorepo, its teams and its changes are invented.

![The plan: four refactors in 3.5 days bring reviews from 28 to 11](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-lane-boundary-planner/docs/screenshot.png)

## Try it

1. Read the plan. 28 of 48 changes needed a person. Four small refactors bring that to 11. Starting with the most crossing imports saves 3 reviews, the plan saves 17.
2. Press the blue button in the plan. It shows the 17 changes the plan frees. Press one. You see the files an agent must read, the tests it sets off and the owners, today and after.
3. Set **Days you can spend** to 2. The plan changes, and 15 changes still need a person. Set it back to 5.
4. Under **Refactors the import graph suggests**, tick the row that splits the entry of `forms`. One more change now needs a person, so 12 in all. **Back to the best plan** undoes it.
5. Press **Check this change**. The files are fine, but the sample diff removes a test check, so a person has to review it.

## What it does

| Part | What it does |
|---|---|
| The plan | Picks refactors within your days, next to the plan by import count |
| Your limits | Reading, test minutes, protected paths, change volume and review capacity |
| Refactors the import graph suggests | Lists them with their days and effect, alone and in the selection |
| The changes, replayed | Shows why each change needs a person, before and after |
| Hand the selection to an agent | Writes a work list (file moves, entry edits, import rewrites), package exports for a split, and an `AGENTS.md` |
| Check one change | Judges a pasted diff or list of paths |
| Use your own repository | Reads a folder and a git log in the browser |

## How the AI is kept honest

- **Whether a file list is safe comes from the import graph.** A change may merge without a person when it has one owner, has tests, touches no protected path, and stays inside your reading and test limits. Tests can still miss a mistake.
- **Refactors are judged together.** Some free nothing alone, and some send changes back to a person. The search tries the combinations of up to 11 refactors. Over 200 files it tries fewer and may miss a better plan.
- **Green can be faked, so the lines are read too.** Fixed rules look for removed test checks, skipped tests, silenced type errors, lost permission checks, deleted data, pipeline edits and new dependencies. They match known patterns only, so a check that was swapped for a weaker one gets through.
- **A model can add a concern, not clear one.** Its remark must quote a changed line, or it is dropped. The remark itself can still be wrong. Without a model the fixed rules still run, and the screen says so.

![A change checked: the graph is satisfied, the removed test check is not](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-lane-boundary-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  R[Sample, or a folder and git log] --> P[Reader: packages, imports, owners]
  P --> G[File graph]
  G --> J[Lane rule per change]
  J --> W[Search in a web worker]
  W --> U[React page]
  U -->|pasted diff| A[FastAPI]
  A --> X[Fixed rules]
  A --> M[Language model, optional]
  X --> U
  M -->|quoted line check| U
```

## Stack

| Layer | Choice |
|---|---|
| Rule, search and page | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI |
| Model | A chat completions endpoint, called with httpx |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```sh
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/agent-lane-boundary-planner
docker build -t agent-lane-boundary-planner .
docker run --rm -p 8080:8080 agent-lane-boundary-planner
```

Open http://localhost:8080. To use a model, pass `LLM_GATEWAY_URL` with an OpenAI-compatible address, and `LLM_MODEL` and `LLM_API_KEY` if it needs them.

## Technical details

- **Your repository:** folders and logs stay in the browser and are gone after a reload. A diff you check goes to the server and, if one is set, to the model. It is not stored.
- **What the reader understands:** `package.json` and `project.json` packages, `exports`, `tsconfig.json` paths, `CODEOWNERS`, and static, dynamic and `require` imports. It reads text with patterns, not a compiler, so computed imports are missed. A folder may hold 3,000 code files.
- **Reading:** the changed files, what they import, and everything behind an import that reaches past a package's entry.
- **Estimates:** days come from import counts and can be edited. For your own repository, test minutes are guessed from the number of test files.
- **Tests:** graph cases worked out by hand, a small repository as text, handover files, diff rules, bad model replies and a dead model address.
- **Not included:** pull request hooks, other languages, and applying the refactors.
