# Change Weekend Answer Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://change-weekend-answer-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

IT managers are asked to judge plans that an AI wrote. A confident plan can pass because it
reads well, even when there is no time left to undo a failed change. This app puts each step
on the clock, checks it against the rules of the change window, and writes the smallest
correction that works. It also tests the brief itself: can it tell a good answer from a lucky one?

**Live demo: [change-weekend-answer-check-demo.tanglement.dev](https://change-weekend-answer-check-demo.tanglement.dev)**

The company, the systems and the answers are invented.

![A polished answer rejected, with its plan drawn on the clock](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/change-weekend-answer-check/docs/screenshot.png)

## Try it

1. The page opens on **Answer A**. It is the best written of three, and the verdict is **Reject**. Click the first finding, **No time left to back out**. The storage firmware ends at 05:30, its backout would run to 07:00, and the window closes at 06:00. The sentence that caused it lights up.
2. Press **Write the corrected answer**. A new answer opens with the verdict **Accept** and a table of the 4 steps that had to change. One is to leave the storage firmware out.
3. Open **Test the brief**. Ten rules can catch a planner who forgets them, one only sometimes. The deadline rule **Tests nothing**: a plan that ignores it still comes out right.
4. Press **Set CHG-1 due to Sat 23:00**, then **See the answers**. The brief is harder now, and **Answer B** has gone from Accept to Reject.
5. Choose **Draft: certificate night** in the **Brief** menu and open **Test the brief**. It has no answer. The page names the three rules that clash and offers three repairs.

## Screens

| Screen | What it does |
|---|---|
| Grade the answers | Verdict, timeline, findings and the answer line by line. **Edit answer**, **Paste an answer** or **Ask for a new answer** |
| Findings | Each one shows the sum behind it. **I disagree** sets it aside with your reason, and the verdict follows |
| Test the brief | For each rule, whether the brief catches a planner who forgets it, or why the brief has no answer |
| Facts of the brief | Change a time or a duration, or paste your own brief as YAML. Answers are graded again |
| Evaluation sheet | A Markdown download with verdict, findings, your reasons and a reference solution |

## How the AI is kept honest

- **The model never gives a verdict.** Rules in code decide. A model can only write an answer to be graded, or point to a sentence the reader missed.
- **Its quotes are checked.** For a missed step the model returns a quote. Code refuses a quote that is not in the answer, and reads the time and owner from the quote itself.
- **The reference solution is searched for, not written from taste.** The solver tries every order and owner within its limits. If the search is cut short, the page says so.
- **A gap in reading is not called a mistake.** A change that is named without a readable time gives **Unclear**, not **Reject**, unless something else is broken.
- **It works without a model.** A simple planner that forgets backout time on purpose writes the new answer, and the page says so.

![The test of a brief, with one rule that tests nothing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/change-weekend-answer-check/docs/detail.png)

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
export LLM_GATEWAY_URL=...   # optional, an OpenAI-compatible address
(cd web && npm ci && npm run build && npm test)
pip install -e ".[dev]"
pytest -q
python -m uvicorn answercheck.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. Your work lives in the open page, so other visitors cannot see it, and a reload or **Reset sample data** clears it. With a model configured, **Ask for a new answer** and **Find the rest with AI** send text to it.
- **Why the search is complete:** fixed limits never move, and every other limit gets easier when earlier work ends sooner. So starting each change as early as allowed, for every order and owner, is enough.
- **Limits:** up to 8 changes, 6 people, 4 windows and 12,000 characters per answer. Each request gets 6 seconds of search. When a brief needs more, rules show as **Not proven**.
- **Reading:** English lines, tables, blocks and simple sentences. The first start time given for a change counts. Tone is left to the person grading.
- **Tests:** expected results were worked out by hand, and the solver is compared with trying every hour on 30 random small briefs.
- **Not included:** sign-in, saved history, a ticket system connection, and people working more than one shift.
