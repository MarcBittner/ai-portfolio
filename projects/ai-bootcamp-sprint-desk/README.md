# Sprint desk for an AI engineering bootcamp

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teaching working developers in sprints means checking each lesson before class, running a code
demo and grading team projects. This app does all three, and shows who is falling behind.

This project has no public live demo; run it locally with the commands below. All programs,
teams and work shown are invented.

![The sprint desk with lessons and teams](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-bootcamp-sprint-desk/docs/main.webp)

## Try it

1. Look at the first section. Each lesson shows its minutes against the 90-minute limit, and the old lines of code with their replacements. On the agents lesson press its fix button: the lines are replaced, and the lesson stays over time.
2. Press **Run demo**. A small search ranks notes for the question and shows the mean reciprocal rank on five test questions.
3. In the third section, find the fellow with no submission and press **Open**.
4. Paste a `tokenize` and `score` function, write a note that names the metric, a baseline and a limitation, then press **Submit and regrade**. With passing work, the team's behind count drops.

## What it does

| Part | What it does |
|---|---|
| Prepare the sprint | Lesson length and outdated lines of code, with a fix button |
| Live lecture | A working BM25 search with an evaluation score |
| Capstone teams | Test results, rubric scores and statuses |

## Why it is built this way

- **A lesson is ready by two plain rules.** Its segments must add up to 90 minutes or less, and its code must contain none of six listed outdated strings. Other outdated code passes, and the fixed lines are not run.
- **A fix changes text only.** The button swaps each listed string for its replacement. Lesson length is left to the instructor.
- **Submitted code runs as a separate process.** The grader stops that Python process after 3 seconds; processes the code starts itself keep running. It runs five checks. This is not a sandbox: the code can do what the server's user can.
- **The write-up judge is a keyword rubric.** It looks for words for the metric, a baseline and a limitation. No model is called, so a note can pass by naming the words.
- **Behind is a fixed rule for readable results.** No submission, a run that times out or reports an error, fewer than four checks passed, or a rubric score under two. The grader trusts what the process prints, so submitted code can forge a result, or print something that breaks the team list.

![A regraded submission and the team tables](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-bootcamp-sprint-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Lesson rules]
  A --> D[BM25 demo]
  A --> G[Grader]
  G --> P[Separate Python process]
  G --> J[Keyword rubric]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Data | In memory, no database and no model |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/uvicorn sprint_desk.api:app --port 8080
```

## Technical details

- **Demo:** BM25 with k1 1.5 and b 0.75 over six short notes. The score shown is for the fixed five questions, so changing your question does not change it.
- **Checks:** lowercasing, punctuation, a numeric score, a matching document scoring above an unrelated one, and a mean reciprocal rank of at least 0.8.
- **State:** lesson fixes and submissions are shared by everyone using the same server and reset on restart.
- **Safety:** there is no sign-in. Anyone who can reach the server can run Python on it, so keep it on your own machine or add a real sandbox.
