# Dual-Tunnel Cutover Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dual-tunnel-cutover-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Some sites carry classified traffic through two encrypted tunnels, one inside the other, as in CSfC. During an encryption upgrade, one paste in the wrong order can cut off a site and the only way in to repair it. This app reads the configs and planned changes, shows who loses their link and when, and looks for an order that keeps every site up.

**Live demo: [dual-tunnel-cutover-planner-demo.tanglement.dev](https://dual-tunnel-cutover-planner-demo.tanglement.dev)**

The network, sites and changes are invented.

![Timeline of the submitted order, with four of five sites going dark](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dual-tunnel-cutover-planner/docs/screenshot.png)

## Try it

1. Read the red **HOLD** banner. In the submitted order 4 of 5 sites go dark, an hour after a paste that looked fine, and 8 pastes become impossible.
2. Press **Apply all 3 fixes**. The banner now reads **NO SAFE ORDER**. **Blocked, and why** gives the reason: RIDGE has one path, so its gateway and the hub would have to change together.
3. Press **Bridge the hubs** in the banner. Each hub change is split in two: **GO, STOP AFTER STEP 16**, and every site keeps all its paths.
4. In the CALDER-OUT row press **Commands** to see the paste, the proof and the command that keeps it. Then press **This step failed**. The new plan has 8 safe steps, and the hubs keep the old suite because CALDER needs it.
5. Press **End rehearsal**, then **Download runbook**.

## What it does

| Part | What it does |
|---|---|
| Timeline | Paths left per site, as submitted or in the planned order |
| Fix before the window | Faults that no order can cure, with the config line and a fix |
| Safe order | Steps to paste, prove and keep, with rollback and a place to stop |
| Rules for this window | Paths to keep, window length, and what each site allows |
| What the tunnels agree on | Suite and packet size on each path, today and at the end |
| The package | Edit configs and changes, or load your own gateways |

## Why it is built this way

- **It knows that failure comes late.** An edit does not touch a running tunnel. A clock on each key lifetime shows the latest time a tunnel can drop. For IOS XE and Junos this is assumed, not tested.
- **It searches, it does not guess.** A step needs enough paths left at each site and a gateway that can be reached. **NO SAFE ORDER** means the reachable safe states ran out. If the search limit comes first, the page says **NOT PROVEN**.
- **Both layers count together.** An inner tunnel needs an outer one that carries it and packets that fit. A normal circuit takes 1390 bytes, the satellite one 1290. MSS settings are not read.
- **One layer is not accepted.** If a dropped tunnel would let inner packets follow the default route out, that state is refused, even for a site that may go dark. Limits: static routes only, and a site that leaked before the first paste is exempt.
- **The rules were checked against real gateways.** `lab/ipsec_lab.py` runs two strongSwan gateways and records what they do. The tests compare the planner with that recording. No router was in the lab.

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
| Lab | strongSwan 5.9 in network namespaces |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd web
npm ci && npm run build && npm test
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn tunnelplan.main:app --port 8080
```

Then open `http://localhost:8080`.

## Technical details

- **Privacy:** the browser holds the package; the server stores none of it. Use lab or sanitised configs only.
- **Target suite:** the CNSA 1.0 values. ESP with AES-256-GCM; IKE with AES-256, SHA-384 or SHA-512, group 15, 16 or 20. CNSA 2.0 is not modelled.
- **Assumed, not tested on hardware:** IOS XE and Junos use new settings when a tunnel's lifetime ends. strongSwan kept the old ones through a forced IKE rekey.
- **Runbook:** the commands were not run on real devices. Clearing a tunnel interrupts it; the timeline does not draw that gap. On Junos the last clear drops all IPsec tunnels of the gateway.
- **Access:** a hub is taken to have staff on site. Others need a tunnel, unless **Console on site** is ticked.
- **Limits:** static routes and IPv4 only. Dynamic routing, SD-WAN policy, certificates and peer identities are not read. Up to 40 gateways and 60 changes. The search stops at 40,000 states or 6 seconds.
- **Tests:** packet sizes worked out by hand, the lab recording, brute force on a small package, damaged configs.
- **Not included:** sign-in, saved plans, device connections.
