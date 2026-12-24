# AI fabric blueprint

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-fabric-blueprint-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team bringing a new GPU site online has to pick a network design, turn it into thousands of
cables with a known place for each, and then find the ones that were plugged in wrong. This app
does the sizing, writes the port map, parts list and switch configuration, and checks what a
switch reports against the plan.

**Live demo: [ai-fabric-blueprint-demo.tanglement.dev](https://ai-fabric-blueprint-demo.tanglement.dev)**

The sites and switch readings are invented.

![Topology screen for a 1,024 GPU site with the design choices compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-fabric-blueprint/docs/topology.webp)

## Try it

1. The page opens on **1. Topology** with 1,024 GPUs, RoCEv2 and a rail-optimized design: 24 backend switches in 2 tiers. **The same site built the other ways** sets it beside fat-tree and higher oversubscription.
2. Change **GPUs** to `16384` and press **Design site**. The site now needs 3 tiers, with core switches above the pods. Set it back to `1024` and press the button again.
3. Open **2. Blueprint**. Read the **Bill of materials**, then choose a leaf under **Device** and press **Switch config** for its interfaces and BGP neighbours. **Download port map (CSV)** gives the cabling plan.
4. Open **3. Bring-up check**, press **Load a first-day sample**, then **Check cabling**. The verdict is HOLD, with a swapped pair, a dead link, low receive power and a wrong neighbour, each with what to do.
5. In the box, change `1/43 down` to `1/43 gpu-0043 rail1 -2.1` and press **Check cabling** again. The dead link leaves the list.

## What it does

| Part | What it does |
|---|---|
| Topology | Sizes leaves, spines and cores from GPU count, switch type, design and oversubscription |
| Comparison | The same GPU count as rail-optimized and fat-tree, at three oversubscription settings |
| Bill of materials | Switches, NICs, transceivers, trunks and cables, with 5% spares on the parts that fail or get damaged |
| Addressing and routing | RoCEv2: address blocks, ASNs and lossless class. InfiniBand: what the subnet manager owns |
| Port map | Each cable with both device ports, speed and media, as a CSV |
| Frontend fabric | A leaf pair per 48 servers with EVPN/VXLAN, sized and cabled beside the backend |
| Bring-up check | Compares neighbour and receive power lines with the port map |

## Why it is built this way

- **One link list feeds parts, configuration and the check.** The parts list, port map, switch configuration and cabling check are built from it, so a change of design moves them together. Limit: the list is rebuilt from the form, so hand edits to an exported file do not come back in.
- **Trade-offs are shown as counts.** Each alternative reports switches, links between switches and the bandwidth each GPU keeps across the spine. Limit: it does not price them or model job run time.
- **Rounding is visible.** Leaf ports are split in multiples of eight, so the 2:1 setting can build 1.67:1. The table prints the ratio that was built. Limit: the dropdown still says the ratio you asked for.
- **A swapped pair is one finding.** When two ports each reach the other's neighbour, the check reports one job: swap them. Limit: a rotation of three or more cables is listed as separate wrong neighbours.

![Bring-up check listing four faults on one leaf switch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-fabric-blueprint/docs/bringup.webp)

## Architecture

```mermaid
flowchart LR
  F[Site form] --> A[FastAPI]
  A --> S[topology.py: sizing and comparison]
  S --> B[blueprint.py: links, parts, addresses, config]
  B --> C[bringup.py: plan against switch report]
  A --> W[Static page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | Plain HTML, CSS and JavaScript |
| Exports | Port map as CSV, Ansible inventory as YAML |
| Tests | pytest, checking port use and switch port limits across site sizes |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
python -m fabricplan    # http://localhost:8080
```

## Technical details

- **Privacy:** the server keeps no visitor data. Pasted switch output is checked in memory and returned.
- **Sizes:** 8 to 16,384 GPUs at 8 GPUs a server. Two tiers while the leaves fit the spine's ports, otherwise three.
- **Switch types:** InfiniBand NDR and XDR, and RoCEv2 at 400G and 800G. Port counts follow public product families; check them against the datasheet.
- **Media:** up to 3 m is DAC, up to 30 m is AOC, longer is transceivers with an MPO trunk.
- **Switch configuration:** interfaces and eBGP for RoCEv2 backend switches in FRR style. It does not include PFC, ECN or buffer commands, which differ by vendor. The lossless class is listed as a plan only.
- **Not included:** InfiniBand subnet manager files, frontend switch configuration, NCCL or burn-in runs, rack layout, power and prices.
- **Receive power:** the default floor of -6.0 dBm is an example. Set it to your transceiver's limit.
