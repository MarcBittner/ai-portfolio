# Long-Run Deploy Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://long-run-deploy-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team ships code every day to the same GPU cluster that runs mold simulations for many hours. One
harmless-looking merge can kill those runs, and the milling machines then wait for the results. This app
reads the merge before it ships, says what it would destroy, and finds a way to ship that destroys nothing.

**Live demo: [long-run-deploy-gate-demo.tanglement.dev](https://long-run-deploy-gate-demo.tanglement.dev)**

The cluster, the parts and the times are invented. The behavior of Nomad, the scheduler, was recorded from a real server.

![The gate stops a merge that would kill five running simulations](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/long-run-deploy-gate/docs/screenshot.png)

## Try it

1. Read the first screen. It says **Do not ship this merge**: five simulations would lose 25 h 21 min of solving, two machines would wait, and two export-controlled parts could start on cloud nodes.
2. Press **Keep controlled parts on cleared nodes**. The missing rule goes into the merged jobspec and the answer changes to **Do not ship it yet**.
3. Press **Show: Save first, then ship**. Every run now saves in time and nothing runs again. Below are the four steps to do it, with the text to copy.
4. Press a simulation in the timeline to read its stop: the signal, the time it has left, and whether it saves.
5. Open **Cluster and runs**, change every `saves_on: SIGTERM` to `saves_on: none`, and press **Check these files**. Saving first no longer helps, so the advice becomes **Wait for a quiet moment**, from Thursday 21:00.

## What it does

| Part | What it shows |
|---|---|
| Answer | Ship, wait or stop, with the reasons and the fix |
| Timeline | Work kept, work lost and work left for each run, and the loss for every later ship time |
| Ways to ship this merge | Now, save first, wait, side by side, or a time you pick, compared on lost work and waiting machines |
| What the merge changes | Each changed field, and whether it kills a running simulation |
| The files behind this answer | Both jobspecs and the cluster file, open to your own text |
| Checked against a real Nomad server | Every recorded case next to the answer of this app |

## Why it is built this way

- **The rules were measured.** `scripts/record_nomad.py` runs a real Nomad 2.1.1 server, asks it to plan 46 edits to a running job, and stops real processes with a clock. The tests compare every recorded answer with the app.
- **A longer `kill_timeout` in the same merge does not help.** A running process keeps the grace it was started with. Even an earlier in-place change does not reach it until the Nomad client restarts. The recording shows both, and that the process survives the restart.
- **The client has the last word.** Nomad cuts the grace to the node's `max_kill_timeout`, 30 seconds if nobody set it. The app uses the smaller of the two values and names the one that is too short.
- **No guess about the node.** The app does not predict where Nomad will place a run. It lists every node the jobspec allows. If one of them is not cleared for a controlled part, no way of shipping passes.
- **Unknown means unsafe.** A changed field that was not recorded counts as one that kills the run, and the page says so.

![The plan that lets every simulation save first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/long-run-deploy-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|three files| A[FastAPI]
  P[Pipeline step] -->|three files| F
  A --> F[Forecast: stops, room, floor times]
  F --> J[Jobspec reader and change rules]
  F --> C[Cluster file checks]
  N[Real Nomad server] -->|recorded once| R[nomad_record.json]
  R --> T[Tests and evidence table]
  J --> T
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Files | python-hcl2 for jobspecs, PyYAML for the cluster file |
| Front end | Plain JavaScript and SVG, no build step |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
uvicorn longrun.main:app --port 8080
pytest -q
```

The same check works as a pipeline step. It exits with 0 for ship, 1 for wait, 2 for stop and 3 for files it cannot read:

```bash
cd src/longrun/sample
python -m longrun running.nomad.hcl merged.nomad.hcl cluster.yaml
```

## Technical details

- **Privacy:** the server keeps nothing. Each check carries its own files, so visitors cannot see each other and a restart loses nothing. **Reset sample data** brings the sample back.
- **Input:** each file may have 60,000 characters. `variable` defaults are filled in. Other expressions are compared as text.
- **Rollout:** service jobs follow `max_parallel`, `canary` and `auto_promote`. Batch jobs stop all at once. If no node has room for the new version, the old run stays, as recorded.
- **Limits:** covers service and batch jobs. Run end times come from the cluster file. The case a worker takes after the listed one is not forecast. Ship times are compared for up to 72 hours. Rules with `regexp` or version checks count as met, with a note.
- **Data:** the sample clock is fixed at Thursday 16:10.
- **Recording again:** `python scripts/record_nomad.py /path/to/nomad` needs Linux, root, Docker and a Nomad binary, and takes about a minute.
- **Not included:** a live connection to a cluster, sign-in, and running the steps for you.
