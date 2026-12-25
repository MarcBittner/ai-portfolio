# SRE task proving ground

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sre-task-proving-ground.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People who train AI models on server reliability work need tasks whose grading cannot be
passed by cheating, such as deleting the alarm instead of fixing the fault. This app tries
a task's checks against honest fixes and shortcuts, then lets a reviewer accept it.

**Live demo: [sre-task-proving-ground.demo.tanglement.ai](https://sre-task-proving-ground.demo.tanglement.ai)**

All systems, files, traffic and authors are invented. No model is called.

![A memory incident task whose first checks are fooled by three shortcuts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sre-task-proving-ground/docs/main.webp)

## Try it

1. With the parcel lookup task selected under **Task**, press **Prove first-draft checks**. It says not to submit: deleting the alerts, scaling to zero and removing the memory limit all pass.
2. Press **Prove hardened checks**. It says the task is ready: both real fixes pass, and the untouched system and the three shortcuts fail.
3. Press **2. Try a solution**, then **Broken system, untouched**. In the deployment file change `memory: 512Mi` to 768Mi and press **Run hardened checks**. The solution is accepted.
4. Press **3. Review queue**, then **Accept** under each task. Three are refused for a failed checklist item. The fourth also needs its two boxes ticked.

## Screens

| Screen | What it does |
|---|---|
| Prove a task | Runs first-draft or hardened checks against each candidate solution |
| Try a solution | Edit the broken files and run the hardened checks on them |
| Review queue | Four submitted tasks, each with an automatic checklist and accept or send back |

## Why it is built this way

- **Each task carries its own shortcuts.** Beside the broken system and two correct fixes sit three ways of cheating, and the hardened checks must get all six right. A shortcut nobody wrote down is not tested.
- **A second correct fix must pass.** A check that demands one particular edit punishes a model for being right. One queued task does exactly that and cannot be accepted.
- **Checks watch the simulated system.** Memory kills, failed requests and the minute a page fires come from small models of each system. A few checks read the files directly, such as whether the alerts were edited.
- **A person still decides.** A task cannot be accepted until each automatic item passes and the reviewer ticks two judgement boxes. Verdicts are not saved.

![The review queue, with a task refused and the failed item named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sre-task-proving-ground/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Review rules]
  A --> C[Task checks]
  R --> C
  C --> S[System simulations]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI, served by Uvicorn |
| Files | YAML read with PyYAML |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/sre-task-proving-ground
pip install -e ".[dev]"
pytest -q
uvicorn sretask.api:app --port 8080
```

## Technical details

- **Three tasks:** pods that keep running out of memory, a release that drops requests, and an alarm that wakes people for nothing.
- **Files read:** a Kubernetes Deployment and a Prometheus style rule file. An alert expression has to be a metric, a comparison and a number.
- **Refused input:** a file over 20,000 characters fails a check and is not run. Common YAML aliases are screened out too.
- **Repeatable:** the simulations use no clock and no random numbers, and the checklist runs each proof twice to compare.
- **Candidates:** the three tasks' shortcuts and fixes are fixed in `tasks.py`.
- **Tests:** they cover each candidate against the hardened checks, the fooled first drafts, the four review outcomes and rejected files.
- **Not included:** a real cluster, a real Prometheus, sign-in and stored verdicts.
