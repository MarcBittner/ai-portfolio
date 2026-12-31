# Does this AI change bring back an old mistake?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://past-incident-change-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent can change your code, pass its own tests, and still repeat something that already hurt your
customers. This page builds checks from a shop's past mistakes and runs them on the agent's change. The
answer is **ready**, or **stopped** with the mistake and the lines.

**Live demo: [past-incident-change-check-demo.tanglement.dev](https://past-incident-change-check-demo.tanglement.dev)**

The shop, its program, its history and its customers are made up.

![A change stopped because it brings back a past mistake](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/past-incident-change-check/docs/screenshot.png)

## Try it

1. Leave the first task (invoice numbers without gaps) selected and press **Check this change**. You read **Stopped**: two invoices would share one number. The agent's own tests read 7 passed.
2. Pick the task that begins "Finance wants each refund" and press **Check this change**. You read **Ready to ship**, with all 5 proven checks passed.
3. Press **Add last week's incident**. A sixth check is proven and the same change is **Stopped**: it expected $27.98 paid back and got $27.99.
4. Press **Start over**. The sixth check is gone.

**Show me in 4 steps** on the page walks the same path.

## What it does

| Part | What it does |
|---|---|
| Four tasks | Each has a change that an AI model wrote, recorded once |
| Verdict | Ready or stopped, plus the result of the agent's own tests |
| Past mistake | Date, what customers met, expected and got, and the lines to blame |
| Checks table | Each check's run where the mistake was caused, where it was repaired, and on the change |
| Thrown out | A check that looked right and proved nothing, with the reason |

## Who runs it this way

- [Defects4J](https://github.com/rjust/defects4j), a public collection of real bugs, takes a bug only when "a triggering test exists that failed before the fix and passes after the fix".
- [SWE-bench](https://arxiv.org/abs/2310.06770) builds its problems from real GitHub issues and the pull requests that answered them.

## Why it is built this way

- **A check must prove itself first.** It runs on the commit that caused the incident and on the one that repaired it. It counts only if the first fails and the second passes. One check on a single-product invoice passes both, so it is thrown out.
- **The line to blame is found by running, not guessing.** Parts of the change are taken out with `git apply -R` until a smallest set remains whose removal makes the check pass. One case needs two files together.
- **The gate reads a plain diff.** It does not know which agent wrote it. No model is called when you press the button.
- **A change that breaks the program is not let through.** A check that cannot run, or takes over 10 seconds, stops the change.
- **Ready does not mean safe.** One recorded change added a second refund function that ignores discounts. The gate passed it, because every check calls the first one.

![The proof of each check and the lines to blame](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/past-incident-change-check/docs/detail.png)

## How the changes were made

Each change is one answer of a Claude model to a saved prompt (`claude -p --model sonnet`, with no tools). Nothing was edited, and a test rebuilds each diff from the answer. Sixteen were recorded. The first eight tasks were ordinary requests and all passed. The next eight aimed at areas with past trouble, and four of those were stopped. The page shows four. The rest are in `changes-not-shown/`.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app.py]
  A --> E[engine.py]
  E --> H[(shop.bundle: git history)]
  E -->|separate process, 10 s limit| C[checks.py and the agent's tests]
  D[changes: recorded diffs] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| History | git, from one bundle file |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and git.

```bash
cd projects/past-incident-change-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m gate
```

Then open http://localhost:8080. To read the shop's history: `git clone history/shop.bundle shop-history`.

## Technical details

- **Privacy:** no sign-in, nothing typed is run or kept, and each request carries its own choice, so visitors do not affect each other.
- **Limits:** the checks call fixed functions of a small program. A renamed or new function can slip past or show as "could not run".
- **Safety:** only the four recorded changes can be run. The separate process is a time limit, not a security sandbox.
- **Data:** the shop has 13 commits and six incidents, all invented.
- **Tests:** they cover the proof rule, each verdict, the blamed lines, a broken change and an endless loop.
- **Assumption:** each incident has one commit that caused it and one that repaired it.
- **Left out:** a trained model, a score and accounts, because a verdict with proof needs none of them.
- **Main choice:** checks are written by hand and proven by history. Having a model write them was not taken, as each would still need this proof.
- **At ten times the size:** run only the checks whose code a change touches, on a queue of workers.
- **Personal data:** none is held, so no data protection duty arises from the content.
