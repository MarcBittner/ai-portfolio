# Kafka node roll check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://kafka-node-roll-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A platform team must replace the servers under its Kafka brokers, often for a routine image update.
Kubernetes moves the next broker once the last one is Ready, but that one may still be copying
missed data, and then Kafka refuses writes. This app plays the planned change first and says go or hold.

**Live demo: [kafka-node-roll-check-demo.tanglement.dev](https://kafka-node-roll-check-demo.tanglement.dev)**

The cluster, its topics and its load are invented.

![A held roll: partitions refuse writes while the pods look fine](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kafka-node-roll-check/docs/screenshot.png)

## Try it

1. Read the verdict, then press **Show the moment it goes wrong**. At 0:02:30 the budget sees 6 of 6 pods Ready and lets broker 4 go, while broker 3 is 11.2 GB behind.
2. In the verdict, press **Wait for in-sync replicas**. Those refusals stop, but the waiting now breaks the EKS limit of 15 minutes, and the update fails partway.
3. Press **Roll one node group at a time**. The update fits. One topic, `export.jobs`, still refuses writes, because it has two copies and needs both.
4. Press **Repair fragile topics first**. The verdict turns to GO, after 37 min 17 s.
5. Press **Get the roll files** for the GitHub Actions workflow and its scripts. Or set **Load during the roll** to 25% and press **Find the smallest fix**: the groups may now roll together.

## What it does

| Part | What it does |
|---|---|
| Verdict | Go, go at a cost, or hold, with the reasons and the safeguard that answers each |
| Safeguards | Switches that change the roll, and a search for the shortest list that clears it |
| The roll, minute by minute | Each broker in sync, behind or down, with what Kubernetes sees and what Kafka does |
| Roll files | Workflow, gate script and topic repair for a cleared roll |
| Your numbers | Load, restart times, catch-up speed, producer timeout and error budget |
| Check your own cluster | Takes a Terraform plan, kubectl output, topic description and write rates |

## Why it is built this way

- **It follows the in-sync set of the partitions.** A copy leaves when its broker stops and returns after the backlog is gone. The limit: a broker rejoins with its whole backlog at once, while real partitions rejoin one by one.
- **It assumes an unlucky node order.** EKS picks nodes at random, so the app plays all 720 orders of the sample and shows the worst. The limit: large clusters get a random sample of at least 10 orders, and the page says so.
- **The gate script stays closed on doubt.** `gate.sh` opens the disruption budget for one eviction when Kafka reports no lagging copy. An error or timeout counts as lagging. The limit: an operator or GitOps controller that owns the budget must be paused first.
- **The idea was tried on real brokers.** With a disruption budget alone, three real Kafka brokers refused 2,679 writes. With the gate they refused none. The limit: the forecast said 9.8 s of refusals and 14.2 s were measured, so trust the verdict more than the clock.

![The cleared roll: one broker at a time, no refused writes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kafka-node-roll-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Terraform plan, kubectl output, topics, rates] --> R[read.py: parse and join]
  R --> S[roll.py: play the roll in many orders]
  S --> E[explain.py: verdict and reasons]
  S --> F[files.py: workflow, gate.sh, topic repair]
  E --> W[FastAPI and the page]
  F --> W
  E --> C[cli.py and action.yml]
```

## Stack

| Layer | Choice |
|---|---|
| Check | Python 3.11, NumPy, PyYAML |
| Web | FastAPI, Uvicorn, Pydantic, plain JavaScript and SVG |
| Automation | Bash gate script, command line tool, composite GitHub Action |
| Tests | pytest, ruff |
| Lab | Kafka, kube-apiserver, Terraform |

## Run it

Needs Python 3.11 or newer and Bash.

```bash
cd projects/kafka-node-roll-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
noderoll check --plan src/noderoll/samples/plan-ami.json --cluster src/noderoll/samples/cluster.json --topics src/noderoll/samples/topics.txt --rates src/noderoll/samples/rates.json || echo held
python -m uvicorn noderoll.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** pasted files are read in memory for one answer. The app has no database, and it writes no file and no log of them. The browser tab keeps its own copy until it closes.
- **Limits:** 60 brokers, 30,000 partitions and 8 MB per request.
- **Sample data:** made by real Terraform, a real Kubernetes API server and a real six-broker Kafka (`lab/`). The write rates are typed in.
- **Tests:** rolls worked out by hand, broken input files, the gate script against a stand-in cluster, and the recorded lab rolls in `docs/`.
- **Assumptions:** dedicated broker nodes, capacity for new ones, constant load.
- **Left out:** KRaft quorum, consumer lag, log recovery after a hard kill, and Karpenter. The four files do not cover them.
- **Main choice:** a forecast from files. An agent in the cluster would see more, but it needs access.
- **At ten times the size:** read topics from the Kafka admin API and play orders in parallel.
- **Duties on data:** the files describe systems, not people. Plans can hold secrets, so run the command line tool in your own network.
