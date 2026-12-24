# Change Weekend Answer Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://change-weekend-answer-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

IT managers are asked to judge change plans that an AI wrote. A plan can pass because it
reads well, even when there is no time left to undo a failed change. This app puts each step
on the clock, checks it against the rules of the change window, and writes a corrected plan.
It also tests the brief itself: can it tell a good answer from a lucky one?

**Live demo: [change-weekend-answer-check-demo.tanglement.dev](https://change-weekend-answer-check-demo.tanglement.dev)**

The company, the systems and the answers are invented.

![A polished answer rejected, with its plan drawn on the clock](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/change-weekend-answer-check/docs/screenshot.png)

## Try it

1. The page opens on **Answer A**. It reads best of the three, and the verdict is **Reject**. Click the first finding, **No time left to back out**. The storage firmware ends at 05:30, its backout would run to 07:00, and the window closes at 06:00. The sentence that caused it lights up.
2. Press **Write the corrected answer**. A new answer opens with the verdict **Accept** and lists the 4 steps that had to change. The storage firmware is left out.
3. Open **Test the brief**. Ten rules can catch a planner who forgets them, one only sometimes. The deadline rule **Tests nothing**: a plan that ignores it still comes out right.
4. Press the **Set** button there (`CHG-1 due` to `Sat 23:00`), then **See the answers**. **Answer B** has gone from Accept to Reject.
5. Choose **Draft: certificate night** in the **Brief** menu and open **Test the brief**. The page names three rules that clash and offers three repairs.

## What it does

| Part | What it does |
|---|---|
| Grade the answers | Verdict, timeline, findings and the answer line by line. **Edit answer**, **Paste an answer** or **Ask for a new answer** |
| Findings | Each shows its reason. **I disagree** sets it aside with your own reason, and the verdict follows |
| Test the brief | For each rule, whether the brief catches a planner who forgets it, or why the brief has no answer |
| Facts of the brief | Change a time or a duration, or paste your own brief as YAML. Answers are graded again |
| Evaluation sheet | A Markdown download with verdict, findings and your reasons, plus a reference solution after Reject or Revise |

## How the AI is kept honest

- **The verdict comes from code, not from a model.** A model can write an answer to be graded, or point to a sentence the reader missed. Limit: code knows only the rules and facts shown under **Test the brief**.
- **A model's quote is checked before it counts.** Code refuses a quote that is not in the answer, and reads the time and owner from the quote itself. Limit: code cannot tell whether the quote is about the right change.
- **The corrected plan is searched for, not written from taste.** The solver tries the possible orders and owners and keeps the plan with the fewest changed steps. Limit: a large brief can use up the time allowed. The page then says so.
- **A gap in reading is not called a mistake.** A change named without a readable time gives **Unclear**, not **Reject**. Limit: if another rule is broken, the verdict is still **Reject**.
- **It works without a model.** A simple planner writes the new answer and the page says so. Limit: that planner forgets backout time on purpose.

![The accepted answer is rejected after the deadline in the brief moved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/change-weekend-answer-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, holds all visitor state] -->|brief and answer| A[FastAPI]
  A --> R[Reader: text to steps]
  R --> G[Grade: rules and statements]
  A --> S[Solver: best plan, correction, rule test]
  S --> G
  A -.->|new answer, missed steps| M[OpenAI-compatible model]
  M -.->|quote checked by code| R
```

## Stack

| Layer | Choice |
|---|---|
| Rules, reader, solver | Python 3.11, no solver library |
| API | FastAPI, Pydantic, PyYAML |
| Page | React 18, TypeScript, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
# optional model: export LLM_GATEWAY_URL=<address with /v1/chat/completions, no key needed>
cd web
npm ci
npm run build
npm test
cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn answercheck.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. Your work lives in the open page, and a reload or **Reset sample data** clears it. With a model configured, **Ask for a new answer** sends it the brief and **Find the rest with AI** sends it the answer. Your network address goes along.
- **Backout:** each backout is checked as if only that change failed.
- **Limits:** up to 8 changes, 6 people, 4 change windows and 12,000 characters per answer. Each request gets 6 seconds of search. After that, rules show as **Not proven**.
- **Reading:** English only: lines, tables, blocks and simple sentences. The first start time counts.
- **Tests:** expected results were worked out by hand. The solver is compared with trying every hour on 30 random small briefs, corrections on 12.
- **Not included:** sign-in, saved history, a ticket system connection, people working two shifts.
