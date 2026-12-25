# Site failover and firewall desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-failover-firewall-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company with a head office, three fulfillment centers and systems in the cloud needs to
know what stops working when a line is cut or a firewall fails. This app lets a network
engineer break things on a diagram, check the firewall rules that protect card data, and
write the plan for a maintenance window.

**Live demo: [site-failover-firewall-desk-demo.tanglement.dev](https://site-failover-firewall-desk-demo.tanglement.dev)**

All sites, carriers, traffic figures and firewall rules are invented.

![A carrier outage taking one fulfillment center offline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-failover-firewall-desk/docs/main.webp)

## Try it

1. On **Outage drill**, press **Cut carrier Metrocable**. Fulfillment South goes **OFFLINE** although it has two circuits: both come from that carrier. **What to do now** lists the first calls to make.
2. Under **Single points of failure**, tick **Move South's second circuit to a different carrier** and **Add a second edge firewall at West**. The list is worked out again and no row shows a site offline.
3. Press **Restore all**, then **Cut East fiber**. East moves to its 5G backup. Card payments and phones keep working, the warehouse system is slow, and video and guest Wi-Fi are down.
4. Open **Firewall and PCI check**. Press **Test** to see guest Wi-Fi reach card data. Press **With proposed change**, press **Test** again, and read the commands to apply and to undo.
5. Open **Change plan**, pick the West edge firewall and press **Write the plan**.

## Screens

| Screen | What it does |
|---|---|
| Outage drill | Fails a circuit, a carrier or a firewall, shows it on a diagram and lists bandwidth per site and service |
| Firewall and PCI check | Tests eight business requirements against an ordered rule base and lists the findings |
| Change plan | Writes impact, checks, steps and back-out for taking one thing out of service |

## Why it is built this way

- **The diagram and the tables come from one model.** `wan.py` holds the circuits, and both are drawn from its answer. The limit: it models one path per site to the cloud, with no load sharing between circuits.
- **Traffic is shed in business order.** Card payments are served first, then phones, the warehouse system, video and guest Wi-Fi. The order is fixed in code and does not measure real packet queues.
- **Weak points are found by failing each thing in turn.** `risk_scan` runs the same simulation once per circuit, carrier and firewall. Two failures at once are not scanned.
- **The firewall check reads rules in order, as a firewall does.** The first match decides, so a temporary rule placed high can hide a block below it. It matches zones and single ports, not addresses or applications.

![Firewall requirements failing because of a temporary rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-failover-firewall-desk/docs/after.webp)

No language model is used. The answers come from rules you can read and test.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[wan.py: failover and weak points]
  A --> F[firewall.py: rule audit]
  A --> C[change.py: maintenance plan]
  C --> W
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.12, FastAPI, Uvicorn |
| Page | One HTML file with an SVG diagram |
| Data | Written into the Python modules |
| Tests | pytest with the FastAPI test client, ruff |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m netdesk   # http://localhost:8080
```

## Technical details

- **State:** the server stores nothing. The drill sends the failed items and ticked fixes with its request, so visitors do not affect each other. A change plan looks at its own target, not at the failures pressed in the drill.
- **Sizing:** demand is a busiest-hour figure in Mbps per service. A circuit serves that list in priority order until it is full.
- **Plan text:** the change plan is a template filled from the simulation. It is a draft to review, and it is not sent to any device.
- **API:** `/api/network`, `/api/firewall`, `/api/firewall/test`, `/api/change`, `/health`. An unknown failure, zone or port returns 422.
- **Not included:** routing protocols, packet capture, device login, and real vendor configuration syntax.
