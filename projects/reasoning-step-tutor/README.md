# Algebra tutor that finds the first wrong line

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://reasoning-step-tutor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A student who gets an algebra answer wrong often cannot see where it went wrong. This app reads the
working line by line, marks the first wrong line, names the likely mistake where it can and asks a
guiding question. A teacher sees the class.

**Live demo: [reasoning-step-tutor.demo.tanglement.ai](https://reasoning-step-tutor.demo.tanglement.ai)**

The learners and their results are invented.

![A worked solution with the first wrong line marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reasoning-step-tutor/docs/main.webp)

## Try it

1. Press **Sign in as student**.
2. Press **Slip: 3 times the bracket, second term forgotten**, then **Check my steps**. Line 1 is marked wrong, the later lines carry the slip, and a question appears with a note of who wrote it.
3. Press **Correct worked solution**, then **Check my steps**. It reads "Solved: x = 11" and suggests what to try next.
4. Press **Sign in as teacher**, then **Class board**, then **Rebuild from event log**. The board is rebuilt from the log of checks.
5. Press **Call teacher endpoint as a student**. The server answers 403.

## What it does

| Part | What it does |
|---|---|
| Sign in | A name and a role, with no password |
| Problem and steps | A box for the worked solution, with verdicts under it |
| Guiding question | A model's question if it passes the screen, or a built-in one |
| My mastery | A score per skill, updated when a check solves the problem or names a mistake |
| Class board | Each learner's solved count, weakest scored skill and counted mistakes |

## How the AI is kept honest

- **Code marks the lines.** Lines are compared with the one before by exact fractions, until one cannot be read. A model has no say in the mark. Limit: only linear equations in one unknown are handled.
- **Mistakes come from known slips.** Code tries a few common errors against your line. Limit: an error that fits none gets a general label.
- **A model hint is screened.** A hint with no question mark, or one that trips the length or answer checks, is not shown. Limit: the answer in other words, or the corrected line, can pass.
- **Roles are checked on the server.** A student token cannot open the class board. Limit: anyone can sign in as a teacher.

![The class board rebuilt from the event log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reasoning-step-tutor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  A --> C[Line checker]
  C --> H[Hint: model or built-in]
  A --> L[(SQLite event log)]
  L --> M[Mastery]
  L --> B[Class board]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Store | SQLite in memory |
| Model | Optional chat completions gateway in `LLM_GATEWAY_URL` |
| Page | One HTML file with a script |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn tutor.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**Mastery.** A skill starts at 0.5. Solving a problem raises its listed skills by 0.15 of the gap to 1, and the first mistake in a check lowers its skill by 0.2 of its value, rounded to four places.

**Event log.** A completed check appends an event. Two readers keep the mastery and board tables, each with its own position. The rebuild button replays the log and compares the mastery figures.

**What you can inspect.** A check returns its timing spans, and `/metrics` gives counters and latency buckets.

**Privacy.** With a gateway set, a wrong line can send it the equation, lines of your work and the mistake, with your name and network address in a header. Results are filed under the name you type and are shared by all who use that name. Do not use a real name.

**Limits.** Lines are at most 80 characters and a check takes at most 12 lines. The data is held in memory and is lost on restart.
