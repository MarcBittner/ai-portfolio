# Swarm Training Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://swarm-training-rehearsal.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

Training a model on many machines over the open internet can stall when some are slow or drop out.
This app rehearses such a run before anyone pays for GPU hours, and compares two ways of handling
those losses.

**Live demo: [swarm-training-rehearsal.demo.tanglement.ai](https://swarm-training-rehearsal.demo.tanglement.ai)**

The machines, networks and training data are invented. Time and cloud provisioning are simulated.

![Two policies compared with their loss curves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/swarm-training-rehearsal/docs/main.webp)

## Try it

1. Open the page. A rehearsal runs by itself and shows a card for each policy, with hours, rounds thrown away and accuracy.
2. Tick **Corrupt the newest checkpoint** and press **Run rehearsal**. The event list shows the damaged checkpoint skipped and an older one restored.
3. Press **Fleet as code**, then **Reset state**, **Plan** and **Apply**.
4. Press **A second operator applies the same plan**. The stale plan is refused.
5. Press **Network shaping**, then **Generate commands** to get Linux traffic rules for each kind of machine.

## What it does

| Part | What it does |
|---|---|
| Rehearsal | Runs the same machines and departures once waiting for each live machine and once with a quorum and a deadline |
| Loss chart and events | Shows training loss over simulated hours and a log of notable events |
| Node health | Lists each machine's link, contributions and failures in the quorum run |
| Fleet as code | Plans and applies a simulated cloud fleet and writes a Terraform file |
| Network shaping | Writes `tc` commands from the link numbers |

## Why it is built this way

- **Both policies face the same departures.** They are drawn from the seed before the run. The comparison holds for this simulation only.
- **The model really trains.** A small NumPy network learns an invented spiral data set from the updates that arrive. It says nothing about how a large model would behave.
- **A damaged checkpoint is skipped.** A list written after the data holds checksums for the newest five. The limit: if no listed checkpoint is intact, the run cannot restore.
- **The same plan does not apply twice.** A plan records the state serial it was made against, and apply compares the two. The limit: a reset starts the count again.

![The fleet tab after a refused plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/swarm-training-rehearsal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI routes]
  A --> R[Rehearsal on a virtual clock]
  R --> N[Links and churn]
  R --> M[NumPy model]
  R --> S[In-memory object store]
  A --> F[Fleet plan and apply]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, one HTML page |
| Numerics | NumPy |
| Validation | Pydantic |
| Storage | In the server process, no database |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/swarm-training-rehearsal
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn swarm_rehearsal.app:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**Policies.** Waiting for all starts a round with the machines that are up, and throws it away if one leaves or fails before its update arrives. The quorum policy can drop late updates.

**Links.** Speed is the shaped bandwidth, capped by a standard TCP throughput bound for the given delay and loss. Transfers go in chunks with retries.

**Shared state.** The fleet is shared by visitors and reset by a restart. Recent rehearsal results are kept in memory.

**Cloud.** Nothing is provisioned. The Terraform file is generated text, and the app does not run Terraform or check the file with it.

**Privacy.** The app has no sign-in and takes only numbers and switches. No model service is called.

**Tests.** `tests/test_rehearsal.py` covers the clock, links, checkpoints, conditional writes, the two policies, crash recovery, the stale plan and the API.

**Not included.** No GPUs, no real network traffic, no real cloud accounts and no real training job.
