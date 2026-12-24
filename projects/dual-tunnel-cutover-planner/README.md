# Dual-Tunnel Cutover Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dual-tunnel-cutover-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Some sites carry classified traffic through two encrypted tunnels, one inside the other. When the encryption is upgraded, one paste in the wrong order can cut off a site, along with the only way in to repair it. This app reads the gateway configs and the planned changes, shows who would lose their link and when, and finds an order that keeps every site up.

**Live demo: [dual-tunnel-cutover-planner-demo.tanglement.dev](https://dual-tunnel-cutover-planner-demo.tanglement.dev)**

The network, sites and changes are invented.

![Timeline of the submitted order, with four of five sites going dark](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dual-tunnel-cutover-planner/docs/screenshot.png)

## Try it

1. Read the red **HOLD** banner. In the submitted order 4 of 5 sites go dark, an hour after a paste that looked fine. The timeline marks 8 pastes that can no longer be made.
2. Press **Apply all 3 fixes**. The banner now reads **NO SAFE ORDER**. **Blocked, and why** shows the knot: RIDGE has one path, so its gateway and the hub would have to change in the same instant.
3. Press **Bridge the hubs**. Each hub change is split in two: **GO, STOP AFTER STEP 16**, and every site keeps all its paths.
4. In the CALDER-OUT row press **Commands** to see the paste, the proof and the way back. Then press **This step failed**. The rest is planned again: 8 steps are still safe, and the hubs must keep the old suite because CALDER still needs it.
5. Press **End rehearsal**, then **Download runbook**.

## What it does

| Part | What it does |
|---|---|
| Timeline | Paths left per site, as submitted or in the planned order |
| Fix before the window | Faults that no order can cure, with the config line and a fix |
| Safe order | Steps with commands, expected result and rollback, and a place to stop |
| Rules for this window | Paths to keep, window length, and per site: may go dark, console on site, circuit behind NAT |
| What the tunnels agree on | Suite and packet size on each path, today and at the end |
| The package | Edit any config or change, or load your own gateways |

## Why it is built this way

- **It knows that failure comes late.** An edit does not touch a running tunnel. The planner runs a clock on each key lifetime and shows the latest time a tunnel can drop.
- **It searches, it does not guess.** Every step must leave each site with enough paths and each gateway reachable. If no order exists, all reachable safe states were tried. If the search limit stops it first, the page says "not proven".
- **Both layers count together.** An inner tunnel works only if the outer one carries it and the packets still fit. That is why 1390 bytes is right on a normal circuit and 1290 on the satellite one.
- **One layer is never accepted.** If a dropped tunnel would let inner packets follow the default route out, that state is refused, even for a site that may go dark.
- **The rules were checked against real gateways.** `lab/ipsec_lab.py` runs two strongSwan gateways and records what they do. The tests compare the planner's tunnel rules and packet sizes with that recording.

![The planned order, with the point where the window closes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dual-tunnel-cutover-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page holds the package] -->|configs, changes, rules| A[FastAPI]
  A --> R[IOS XE and Junos readers]
  R --> N[Network model: tunnels, routes, sizes]
  N --> F[Findings and fixes]
  N --> S[Clock for the submitted order]
  N --> P[Search for a safe order]
  P --> K[Runbook steps]
```

## Stack

| Layer | Choice |
|---|---|
| Planner and API | Python 3.11, FastAPI, Pydantic |
| Page | TypeScript, React 18, Vite |
| Lab | strongSwan 5.9 in Linux network namespaces |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
(cd web && npm ci && npm run build && npm test)
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn tunnelplan.main:app --port 8080
```

## Technical details

- **Privacy:** the browser holds the package. The server keeps nothing between requests. The page is public: use lab or sanitised configs only.
- **Target suite:** ESP with AES-256-GCM. IKE with AES-256, SHA-384 or SHA-512, and group 15, 16 or 20. Anything else still offered at the end is reported.
- **Assumed, not tested on hardware:** IOS XE and Junos keep a running tunnel after an edit and use the new settings when its lifetime ends. In the lab, strongSwan kept the old settings even through a forced IKE rekey, so it can fail later than shown.
- **Runbook:** the commands were not run on real devices. Clearing a tunnel interrupts it while it renegotiates, and the timeline does not draw that gap.
- **Limits:** static routes and IPv4 only. BGP and OSPF are named as unused. SD-WAN controller policy, certificates, peer identities and TCP MSS settings are not read. Up to 40 gateways and 60 changes. The search stops at 40,000 states or 6 seconds.
- **Tests:** packet sizes worked out by hand, the lab recording, every possible order of a small package, and damaged configs.
- **Not included:** sign-in, saved plans, device connections.
