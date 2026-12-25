# ML patch grader

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ml-task-patch-grader-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A fix for a machine learning bug can look right and still be wrong. It can stop a crash but
change the numbers, or run faster but produce different output. This app runs each proposed
fix and accepts it only when the measured results meet a written requirement.

**Live demo: [ml-task-patch-grader-demo.tanglement.dev](https://ml-task-patch-grader-demo.tanglement.dev)**

All data and model weights are generated and invented.

![A rejected fix with the measured value of each check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ml-task-patch-grader/docs/main.webp)

## Try it

1. Under **Loss turns into NaN**, press **Run checks**. The original code is rejected, and the line under the table says the log produced the first infinity.
2. Press **Patch A: add 1e-8 inside the log**, then **Run checks**. The loss is now finite but far from the reference, so it is still rejected. **Patch C: use log_softmax** is accepted.
3. Press **Inference is too slow**, then **Patch A: cache keys and values**, then **Run checks**. It is faster, but its tokens soon differ from the reference.
4. Press **Training runs out of memory**, then **Grade all four versions**. **Patch C** passes. The others use too much memory or change the gradients.
5. Set **Residual blocks** to a multiple of 4 from 16 to 64, then press **Run checks** to see the test at that size.

## What it does

The app is one page. Each task has an original and patches to pick from.

| Part | What it does |
|---|---|
| Loss turns into NaN | Compares loss and gradient with cross entropy in float64 |
| Inference is too slow | Compares generated tokens and speed with uncached decoding, and work with a budget set by the token count |
| Training runs out of memory | Compares gradients and peak memory with a plain training step |
| Two training runs disagree | Trains twice and compares the weights, with an accuracy floor |

## Why it is built this way

- **A verdict comes from running the patch and measuring it.** After **Run checks**, each check shows what was measured and what was required. The limit: a check can only catch what it measures, on the task's own generated input.
- **At the default settings, one version of each task is accepted.** The other versions include fixes that hide the symptom and break something else, and tests expect each to be rejected. The limit: with the logit scale set to 1 the NaN bug does not show, and the original code passes.
- **Memory is measured from the C allocator, not estimated from tensor shapes.** It is sampled during the forward and backward passes. The limit: it needs Linux with glibc.
- **Visitors pick from patches that ship with the app.** The grading request takes a task name, a patch name and, for some tasks, a number. The limit: you cannot submit your own code.

![All four versions of the memory task graded side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ml-task-patch-grader/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Command line] --> G[grader.py]
  A --> G
  G --> T[tasks: patches and checks]
  T --> P[PyTorch on CPU, one thread]
  T --> M[Allocator meter and NaN tracer]
```

## Stack

| Layer | Choice |
|---|---|
| Grader | Python, PyTorch on CPU |
| Web | FastAPI, one HTML page |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer on Linux with glibc 2.33 or newer. The second line asks pip to use the smaller CPU build of PyTorch.

```bash
cd projects/ml-task-patch-grader
export PIP_EXTRA_INDEX_URL=https://download.pytorch.org/whl/cpu
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn patchgrader.api:app --port 8080
```

Open port 8080 on your machine. To grade from the command line, run `python -m patchgrader kv-cache`.

## Technical details

- **Speed:** each decoder is timed twice and the best time is used. The bar is 1.5 times the reference measured in the same run, so a busy machine can change the result.
- **NaN tracing:** a `TorchFunctionMode` notes a PyTorch call that turns finite inputs into a NaN or infinity. It does not watch the backward pass.
- **Own code:** checkpointing and SGD are written here to keep the process small.
- **One run at a time:** a lock makes grading requests wait for each other.
- **Source shown:** the page prints the source of the function it runs.
- **Tests:** pytest grades each version of each task and checks the reason for some rejections.
- **Not included:** GPU or mixed-precision behaviour, your own patches and stored results.
