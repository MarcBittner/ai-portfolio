# Security exercise proof bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-exercise-proof-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security exercise can look fine and still teach the wrong thing. Its model answer may call a forgotten password an attack, or its checker may mark a wrong answer right. This bench answers the exercise the way learners will, before they do, and says if it can go out.

**Live demo: [security-exercise-proof-bench-demo.tanglement.dev](https://security-exercise-proof-bench-demo.tanglement.dev)**

All accounts, addresses, logs and lessons are invented.

![The first exercise: do not publish yet, with the count of wrong answers the checker marks right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-exercise-proof-bench/docs/screenshot.png)

## Try it

1. **Find the password spray** is open. The model answer counts failures, so it reports a person who forgot a password. Press **Use the answer that passes**.
2. Press **Tell the learner**, then **Add a hint to the task**. The task now names the attack this query misses, and explains `COUNT(DISTINCT)`.
3. Press **Say it in the task**. The task gets the limit of 10. Now the checker marks 5 wrong answers right, among them a learner who typed the result seen on screen.
4. Press **Also check on** 4 logs. The bench chose the fewest logs that catch all five. The verdict reads **Ready for learners**.
5. Open **Which guessed password worked?** Here the checker marks right answers wrong, because it insists on the word JOIN. Under **Answer it like a learner**, type a query of your own and press **Run this answer**.

## What it does

| Part | What it does |
|---|---|
| Verdict | Counts right and wrong answers against what the checker says about them |
| Findings | Lists what to fix, with the log that proves it and a button that changes the draft |
| The draft | Holds the task, model answer, checker rules, logs and what earlier lessons taught, yours to edit |
| What learners will type | Shows each answer, its difference from the model answer, and the log where it goes wrong |
| Note for the author | Collects open findings, changes and new logs, ready to copy |
| Your own exercise | Takes your task, log and query, up to 400 lines per log |

## How the AI is kept honest

- **Running decides, not opinion.** An answer is wrong when it returns the wrong values on a log whose right answer is known. Limit: a person writes those right answers, and a mistake there misleads the bench.
- **A model only suggests answers.** Press **Suggest more answers** and it plays the learner. The bench drops queries that do not run, and judges the rest. Limit: its label for an answer is shown as written and may not fit the query.
- **It works without a model.** Then a rule puts two common mistakes into one answer, and the page says which of the two wrote them. Limit: the rule knows only its fixed list of mistakes.
- **A slip no log can expose is not called right.** It is listed as not decided. The bench builds extra logs to settle such cases: the smallest log that still counts, one line less, and a column set to one value. Limit: a built log takes the model answer's result as the right one.
- **An unwritten rule is the lesson's fault, not the learner's.** If the task does not say a number, another number counts as a fair guess. Limit: the bench looks for the number and words such as "or more" near it, and does not understand the sentence.

![After four fixes, five wrong answers still pass the checker, and the bench names the logs that catch them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-exercise-proof-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the drafts] --> A[FastAPI]
  A --> P[prove.py: findings and verdict]
  P --> S[sql.py: learner answers from the model answer]
  P --> L[(logs.py: one SQLite database in memory per log)]
  A --> M[ai.py: more answers] -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Queries | SQLite from the Python standard library, read-only |
| AI | Optional gateway with chat completions, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/security-exercise-proof-bench
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn proofbench.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** drafts live in the browser's storage. The server stores none. With a gateway set, the task, the column names and the model answer go to it. The log lines do not.
- **Limits:** one table per exercise, one SELECT per answer, and 8 seconds for a whole check. The right answer must stand in one column.
- **SQL:** a query may only read. It stops after a fixed number of steps, and a result over 1000 rows is refused.
- **Gateway:** `LLM_API_KEY` and `LLM_MODEL` are sent when set. A reply after 25 seconds is given up.
- **Tests:** the rules run on a small log worked out by hand, and the four samples are walked to ready by their own fixes.
- **Not included:** sign-in, shared drafts, other languages than SQL, and import from a course platform.
