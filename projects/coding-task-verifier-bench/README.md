# Check the grader of a coding task before a model trains on it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coding-task-verifier-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding task used to train or test an AI model is only as good as the program that
grades it. This app runs several answers through a grader and says whether the task is
ready to submit, or which wrong answers get through.

**Live demo: [coding-task-verifier-bench-demo.tanglement.dev](https://coding-task-verifier-bench-demo.tanglement.dev)**

The four tasks, their code and their data are invented. No model is called.

![Example tests that accept two wrong answers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-task-verifier-bench/docs/main.webp)

## Try it

1. The page opens on the task "Renamed users keep their old name" and audits its example tests. The verdict is "Do not submit": two wrong answers are accepted.
2. Press **Audit hardened verifier**. The verdict is "Ready to submit", and each rejected answer shows why.
3. Click the candidate "Incomplete: forgets delete" to load it into the editor, then press **Run hardened verifier**. It is rejected with the step where stale data came back.
4. Press **Run jobs by priority**, then **Audit hardened verifier**. The verdict is "Do not submit", because two correct solutions disagree on equal priorities.
5. Tick **Add the tie rule to the statement**. The task is now ready, and the answer that breaks ties by id is rejected.

## What it does

| Part | What it does |
|---|---|
| Task list | Picks one of four tasks: a subtle bug, a feature, a speed fix and a draft |
| Audit buttons | Run the candidate answers through the example tests or the hardened verifier |
| Result table | Shows what each answer should get, what it got and the reason for a rejection |
| Editor | Runs your own answer once through the hardened verifier |
| Reproducible environment | Shows the Python version, the seed, a digest of the task's repository files and those files |

## Why it is built this way

- **A grader is tested with wrong answers as well as right ones.** Each task ships two answers written to pass and at least one written to fail. With the tie rule added, one of the draft task's passing answers should fail too. The limit: a shortcut nobody wrote down is not tried. One that reads the test store's data directly, with no cache, is accepted.
- **The speed task counts work as well as keeping a time limit.** The verifier counts equality tests, less-than tests and hashes of invoice references against a budget. The limit: an answer that uses other comparisons, or copies the references into plain strings, is not fully counted and can pass. A very slow one still hits the time limits below.
- **A verdict has to repeat.** Random inputs come from a fixed seed, and an audit runs each answer three times. A different verdict between runs blocks the task. The limit: your own answer runs once, and the example tests do not compare outputs.
- **A draft statement that allows two behaviours is flagged.** The hardened audit compares the outputs of the correct answers when the tie rule is not added. The limit: the flag appears for the one task that carries such a rule, and the example tests do not raise it.

![The draft task flagged as ambiguous](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-task-verifier-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI] --> E[Audit]
  E --> C[New process for each run]
  A -->|your own answer| C
  C --> S[Import and name screen] --> V[Verifier]
  V --> R[Verdict]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Isolation | A new process with limits on CPU, memory and file size |
| Page | One static HTML file, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer on Linux.

```bash
pip install -e '.[dev]'
pytest -q
python -m taskbench audit
uvicorn taskbench.api:app --port 8080
```

## Technical details

- **The audit command:** it runs the hardened verifier with the tie rule added, and exits 1 if a task is not ready.
- **Limits per run:** 4 seconds of CPU, 400 MB of memory and 8 seconds in all. One server process does at most two runs at once.
- **Submitted code:** up to 6000 characters. It gets a short list of built-ins and can import six standard library modules and the task's other files.
- **Not a sandbox:** these limits suit a throwaway container. Do not rely on them against hostile code on a machine that matters.
- **Data:** submitted code is not saved.
- **Not included:** calling a model, accounts.
