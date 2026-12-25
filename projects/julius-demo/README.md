# Sandbox fleet simulator for data-analysis sessions

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service that runs users' code needs each session to start fast, stay apart from other
customers and not cost too much. This app simulates such a fleet, so an engineer can try a
traffic burst or a host failure and see what happens.

There is no live demo; run it on your own machine. It is a simulation with invented tenants and prices, and no real containers run.

![Four hosts and their warm sandboxes after a burst of sessions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/julius-demo/docs/main.webp)

## Try it

Start the app with the commands under Run it, then:

1. Press **Burst of 200 sessions**. On a fresh start, 20 begin warm, 129 start cold and 51 are refused by the rate limiter.
2. Press **Reset**, then **Noisy tenant**. One tenant sends 150 starts at once and 101 are refused; the other two lose none.
3. Open **2 Isolation** and untick **isolation control (default-deny egress)**. Cells between tenants show a leak. Tick it again.
4. Open **3 Ops**, tick **Spot hosts** and press **Apply**. The cost per 1,000 sessions falls.

## Screens

| Screen | What it does |
|---|---|
| **1 Fleet** | Four hosts with their warm and running sandboxes, a simulated clock, and buttons for a burst, a host failure and a noisy tenant |
| **2 Isolation** | A tenant to tenant reachability table, a probe for one destination and two kinds of network policy file |
| **3 Ops** | Start times against a target, cost, the rate limiter, the audit log and generated configuration files |

A warm start takes 70 ms. With default settings a cold start takes 2.4 s, or 3.6 s on the graphics class, plus any wait
for a free boot lane.

## Why it is built this way

- **Start times are stated constants, not measurements.** The screen prints them. The limit: they show how queueing and pool size behave, not what a real host does.
- **A cold session start waits for a boot lane.** Each host has 16 such lanes, and the wait counts in the start time. The limit: warm pool refills do not use the lanes.
- **Each tenant has its own rate limit.** A burst of 50, then 10 starts a second. The limit: starts refused by this limit are left out of the start-time target and counted separately.
- **The table and the probe apply one rule.** With the control on, traffic between tenants and to unlisted destinations is denied. The limit: it is a rule in the simulator, not a firewall.
- **Starts, probes and settings changes go to an audit list.** Each entry says who, what and the decision. The limit: it is held in memory, keeps the last 5000, and **Reset** replaces it with the entries of the example run.

![The isolation table with the control turned off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/julius-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Page buttons] --> A[API]
  A --> S[Simulated scheduler]
  S --> P[Warm pools and hosts]
  S --> L[Audit list]
  A --> M[Start times, cost and policy files]
  M --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| State | In memory, one simulated fleet per browser |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/julius-demo
pip install -e ".[dev]"
pytest
PYTHONPATH=src uvicorn julius_fleet.api:app --port 8080
```

Open http://localhost:8080 in a browser.

## Technical details

- **Fleet:** four hosts, two of them with graphics cards, 64 slots each, and three tenants.
- **Start target:** 95 percent of starts within 150 ms. A burst of 200 sessions on a fresh fleet misses it, and the Ops screen shows how much of the allowed failure is used.
- **State:** the page sends a random key in a header, and the server keeps the 200 most recently used fleets. A restart clears them.
- **Generated files:** network policies, chart values and infrastructure code are text built from the settings. None of it is applied to anything.
- **Data:** all tenants, hosts and prices are written into the code. Nothing is uploaded.
- **Not included:** running user code, real isolation, sign-in and billing.