# Build test sets for code-writing models

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://code-evaluation-dataset-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Code written by a model can pass the examples it was shown and still be wrong. This tool
grades an attempt with hidden tests as well as the shown ones, and writes up a failure as a
record with a corrected solution and a reason.

**Live demo: [code-evaluation-dataset-builder.demo.tanglement.ai](https://code-evaluation-dataset-builder.demo.tanglement.ai)**

The tasks and the scripted attempts are invented.

![An attempt that passes the examples and fails a hidden case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/code-evaluation-dataset-builder/docs/main.webp)

## Try it

1. Press **Grade a flawed attempt**. The attempt passes both visible examples and fails on intervals that only touch. You see the failing input and a diff to the corrected solution.
2. Press **Catch the shortcut**. This attempt memorised the visible examples. The naive grader passes it and the hardened grader fails it.
3. Press **Ask the live model**. A model writes the function and its code is graded the same way. With no model gateway, the page says so.
4. Press **Open the benchmark**. You see naive and hardened pass rates, failure patterns and how many small breakages the tests catch.
5. Under **Author your own task**, press **Check task**, then **Grade attempt**. The sample attempt is graded as a wrong answer.

## What it does

| Part | What it does |
|---|---|
| Task | Shows the prompt, the visible examples and the reference solution |
| Attempt and verdict | Grades a scripted attempt or a live model's |
| Benchmark and dataset quality | Scripted attempts on nine tasks, both graders side by side |
| Export | A file of failure records and the record schema |
| Author your own task | Your function, test cases and attempt |

## How the AI is kept honest

- **Code decides the verdict.** The model writes attempts and, for its own failures, a short reason. The limit: that reason is checked for length, not for truth.
- **Two graders show what weak tests miss.** The naive one runs the visible examples. The hardened one adds hand-written edge cases, seeded random inputs compared with the reference, a large input for two tasks and a check for memorised examples. The limit: a task you write has no hidden cases.
- **The correction is graded before it is marked verified.** It is the task's reference solution, run through the hardened grader. The limit: it is not a repair of the attempt.
- **Submitted code runs locked down.** A screen refuses import lines outside an allow-list, then a child process gives up all but ten system calls before your code starts. The limit: the code can still report a false result for its own run.

![The benchmark with naive and hardened pass rates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/code-evaluation-dataset-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[Screen] --> X[Locked child process] --> G[Graders]
  G --> R[Records and schema check]
  A --> M[Model gateway] --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, jsonschema |
| Page | One static HTML file |
| Sandbox | A child Python process with seccomp |
| Data | No database; benchmarks are cached in memory |
| AI | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer on Linux, x86-64 or arm64. Elsewhere submitted code is not run.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn dataset_builder.api:app --port 8080
```

## Technical details

- **Known fault:** the **Export failures** button ends in an error, because some records are larger than the 64 KB request limit of the check it calls. Use the export route below for the file.
- **Limits per run:** 192 MB of memory and 8 seconds of wall time.
- **Busy:** a scripted or pasted attempt is answered with 503 when both grading slots are taken.
- **Repeatability:** a seed fixes the hidden inputs. Timing cases depend on the machine.
- **Records:** `GET /api/schema` gives their shape and `GET /api/export.jsonl` exports the records of the scripted benchmark, with `scope` set to `failures` or `all`.
- **Privacy:** with a gateway set, a live attempt sends the task's prompt and function name. After a failure it also sends the task's title, the model's code and the verdict. Code you paste is not sent to it.
- **Limits:** Python only. Breakage counts include changes that behave the same as the original.
