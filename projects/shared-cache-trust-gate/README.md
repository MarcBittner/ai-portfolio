# Shared cache trust gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-cache-trust-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A shared build cache makes CI fast by skipping work it has seen before. When a build step reads a file
that nobody declared, the cache misses the change and hands out an old pass. This app runs each step for
real in a locked sandbox and says which results the cache may keep.

**Live demo: [shared-cache-trust-gate-demo.tanglement.dev](https://shared-cache-trust-gate-demo.tanglement.dev)**

The repository and the change are invented. The runs are real.

![The shared cache says green and the real run says red, with the targets below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-cache-trust-gate/docs/screenshot.png)

## Try it

1. Open the page. The shared cache says "Green": 7 of 7 passed, and 6 of them were not run.
2. Press **Run it for real**. The real run says "Red". `gateway_test` opens: a full batch needs 5120 MB and the KV cache has 4096 MB. The cache hid this, because the test reads `config/limits.json` and BUILD does not say so.
3. Press **Add the missing inputs to BUILD**. Now the shared cache says "Red" too.
4. Press **Put back main's** `config/limits.json`. Both sides are green. One result stays out of the cache: `image_manifest` writes the time into its output.
5. Press **Edit** `tools/describe_image.py`, remove the `built_at` line, and press **Run these files for real**. The cache may now keep all seven.

## What it does

| Part | What it does |
|---|---|
| The shared cache says | Builds main to fill a cache, then builds the change the usual way: same key, old result |
| A real run says | Runs each target of the change twice and compares the outputs |
| Targets | One line per target, with the answer to "May the cache keep it?" |
| What it used | Files, folders, variables and missing files a target asked for, and whether BUILD names them |
| The files: edit them or bring your own | Edit either version, or load a folder |

## Why it is built this way

- **Reads are counted by the other side of a pipe.** Before the first line of a script runs, its process gives up the system calls that open files, start programs or reach the network. Files then arrive only from the parent, which notes each request. The limit: a script can still learn the processor type or measure time without asking.
- **A wrong result is shown, not guessed.** A target is marked wrong when a fresh run differs from the cache and an unnamed input explains it. Unexplained differences stay out of the cache too. The limit: this covers one change.
- **An unstable result gets a cause by experiment.** The second run has another date and another hash order. If the outputs differ, up to three more runs move one thing at a time. The limit: two equal runs do not prove a step stable.
- **Right by luck is not enough.** A result whose key lacks an input is held back, even if that input has not changed yet. The limit: inputs are seen only on the path the script took.
- **The fix is an edit to BUILD.** The app adds the missing entry and leaves the rest alone. The limit: it does not rewrite scripts.

![The change can merge, but one target whose output moves with the clock](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-cache-trust-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page, holds both versions] --> A[FastAPI]
  A --> G[gate.py: keys, three builds, verdicts]
  G --> F[buildfile.py: reads and edits BUILD]
  G --> B[broker.py: answers and notes each request]
  B <-->|two pipes| R[runner.py: script behind the kernel lock]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| Service | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Sandbox | seccomp filter for x86-64 and arm64 |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Linux, Python 3.11 and Node 22.

```bash
cd projects/shared-cache-trust-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python tests/escape_check.py
python -m uvicorn cachegate.main:app --port 8080
```

Then open http://localhost:8080. In a pipeline, `python -m cachegate MAIN_FOLDER CHANGE_FOLDER` prints the same verdicts and exits with 1 when the change must not merge.

## Technical details

- **Privacy:** the service stores no files. Your edits stay in the browser tab and are sent with each run.
- **Limits:** 60 files and 256 kB a side, 12 targets, 5 seconds a run, 25 seconds a check, three checks at once.
- **Data:** the sample is in `src/cachegate/sample`.
- **Tests:** the rule on cases worked out by hand, bad input, and attempts to leave the sandbox in `tests/escape_check.py`.
- **Assumption:** steps are Python scripts with the standard library. BUILD resembles Bazel but is its own small format.
- **Left out:** compilers, remote workers and a stored cache. No language model: running the step answers the question.
- **Main choice:** observe reads and report them together. Hiding undeclared files, the option not taken, stops at the first missing one.
- **At ten times the size:** check a sample of cache hits, on separate workers with a virtual machine around each step.
- **Duties:** no personal data is needed. Scripts may hold trade secrets, so run it inside your own network.
