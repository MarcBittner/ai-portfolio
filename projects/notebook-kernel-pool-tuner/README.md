# Notebook kernel pool tuner

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Each user of a notebook product gets a kernel, a process that holds their variables between
cells. Idle kernels cost money, and stopping them too early loses people's work. This app
runs small real kernels and tests pool settings against a day of demand.

There is no public demo. Run it on your own machine with the commands below.

The demand it replays is invented.

![A cell stopped by the memory limit, with the pool list beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/notebook-kernel-pool-tuner/docs/main.webp)

## Try it

1. On **Live kernels**, press **Set a variable**, then **Use it**. The second cell prints 42, because the kernel kept its state.
2. Press **Allocate 1 GB**, **Open a socket**, **Write outside scratch** and then **Infinite loop**. You see a memory error, two refusals and a timeout that ends the kernel. **Use it** then starts a new kernel and finds no variable.
3. Press **Set a variable** and wait 30 seconds. The pool events list shows that your idle kernel was reaped.
4. Open **Tune the pool** and press **Ask the advisor**. With no model connected, the page says so and shows the best policy the code found.
5. Set **Idle timeout (min)** to 2 and press **Replay these settings**. The day costs less than today's policy, but users lose state too often and the targets fail.

## Screens

| Screen | What it does |
|---|---|
| Live kernels | Runs sample or typed cells and lists the live kernels and pool events |
| Tune the pool | Replays a day under an idle timeout, a warm pool size and a memory limit |
| Eval | Scores the best policy for three workloads and nine labelled proposals |

## How the AI is kept honest

- **The model proposes and the replay judges.** A reply must give the three settings as name=number, and other text around them is ignored. The result is replayed and accepted or rejected with a reason.
- **The comparison policy comes from a search.** The code replays 240 policies per workload. An accepted proposal shows how far it is above the cheapest one that passes.
- **No model means no verdict on a model.** An offline reply, an unreachable gateway or an error status is shown as a note, next to the code's own result. A broken reply body is not handled.
- **The kernel has limits, not walls.** The operating system caps memory, and an audit hook stops the sample socket and file-write cells. It is not a security boundary: a cell can get round the hook, read environment variables and delete files.

![The replay of one day, today's policy beside the tried and best policies](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/notebook-kernel-pool-tuner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> P[Kernel pool]
  P --> K[One Python process per user]
  A --> R[Day replay]
  A -->|optional| M[Model gateway]
  M --> J[Parse, bound, judge] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Kernels | Python subprocesses with resource limits and an audit hook |
| Page | One static HTML file with inline scripts |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer on Linux.

```bash
cd projects/notebook-kernel-pool-tuner
pip install -e '.[dev]'
pytest -q
uvicorn kpool.api:app --port 8080
```

Then open http://localhost:8080. Do not put it on a network where strangers can reach it.

## Technical details

- **Kernels.** Each gets 256 MB of address space, a 3 second wait for a cell's reply and a 1 MB file-size limit. A cell that writes to the reply channel can stall the pool. The pool holds 5 and refuses the next. `KPOOL_TTL_S` and `KPOOL_MAX` change the idle timeout and pool size.
- **Workloads.** Three generated days: a steady weekday, a launch spike and a day of heavy data loads.
- **Cost model.** Nodes hold 14,000 MB of reserved memory each, at a fixed hourly price. It is a model, not a measurement.
- **Targets.** At least 80% of starts under 5 seconds, at most 2% of sessions out of memory, at most 0.35 lost states per session, and no start waiting for capacity.
- **Eval.** The best policy must save at least 25% against today's on each workload, and the gate must sort the labelled proposals correctly. It runs without a model.
- **Privacy.** When a gateway is set, the visitor's address is sent with the advisor request.
- **Not included.** Containers or microVMs per kernel, sign-in, stored history.
