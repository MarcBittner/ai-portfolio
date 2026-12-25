# GPU fabric proof of concept bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-fabric-poc-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company about to buy a network for its AI computers wants proof that the network will keep them
busy. This app sizes the network, tests two ways of running it against agreed pass marks, and
writes one summary for executives and one for engineers.

**Live demo: [gpu-fabric-poc-bench.demo.tanglement.ai](https://gpu-fabric-poc-bench.demo.tanglement.ai)**

The customers and the traffic are invented. The results come from a simple model, not from hardware.

![A proof of concept result for a 512 GPU customer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-fabric-poc-bench/docs/main.webp)

## Try it

1. Press **GPU cloud, 512 GPUs**, then **Run proof of concept**. The banner recommends proceeding. The first setup fails on all-to-all traffic and the second passes five of five.
2. Press **Enterprise AI team, 384 GPUs**, then **Run proof of concept**. The banner says not to sign off yet, and the open items say why.
3. Set **Oversubscription (n:1)** to 1 and run again. The same customer now passes.
4. Press **Show leaf switch config** to see neighbours, queue thresholds and ports for the first leaf switch.
5. Press **Download PoC report** for the written report with targets, measurements and verdicts.

## What it does

| Part of the page | What it does |
|---|---|
| Customer | Three sample customers, with editable size, speed, switch and cable settings |
| Success criteria | Five pass marks you can change before a run |
| Results | The design, and a table and queue chart for each of the two setups |
| For the CTO | Short summary: bandwidth and bill of materials |
| For the network architects | Topology, protocols and flow control thresholds |
| Open items | The best setup's failed criteria and buffer problems |

## Why it is built this way

- **The pass marks are inputs to the run.** Verdicts use the marks you typed. The limit: nothing stops you loosening a mark after seeing a result and running again.
- **Each run compares two setups.** One hashes each flow onto uplinks, the other sprays packets with flow control. The limit: the switch buffer caps their queues differently, and these are the two setups on offer.
- **The model counts shared traffic.** It adds up flows on shared uplinks and models a queue for many-to-one traffic. The limit: it is not a packet simulator and has not been checked against hardware.
- **Sign-off needs five passes and headroom that fits.** Flow control headroom must be under half the switch buffer. The limit: it rests on the marks you chose.
- **The report is written by code.** Its sentences are fixed text and templates filled by code, and the simulation uses a fixed random seed. The limit: **Download PoC report** reruns with what the boxes hold at that moment.

![An oversubscribed design that does not pass, with its open items](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-fabric-poc-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  I[Customer settings] --> S[Leaf and spine sizing]
  I --> M
  I --> C[Leaf switch config]
  S --> M[Link load and incast model]
  M --> V[Verdicts]
  P[Pass marks] --> V
  V --> R[Readouts and report]
  S --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Model | Python, no numeric libraries |
| Page | One HTML file with inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/gpu-fabric-poc-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn fabricbench.api:app --port 8080   # http://127.0.0.1:8080
```

## Technical details

- **Sizing:** two tiers of switches, all ports at the server network card speed, 8 GPUs per server.
- **Traffic:** all-reduce sends to the next server on the same rail. All-to-all samples a set of shifts. The failure test removes one uplink from the first leaf.
- **Incast:** 16 senders into one port, with simplified congestion marking, and pause frames in the second setup.
- **Switch config:** JSON shaped like OpenConfig, for illustration. It is not sent to any device.
- **Privacy and state:** no database, no language model and no sign-in.
- **Not included:** packet-level simulation and three tiers of switches.
