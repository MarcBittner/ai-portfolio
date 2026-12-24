# Plant cutoff decision desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plant-cutoff-decision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

It is ten past two at night and there is malware on the office PCs of a factory. Pull the plug between IT and the plant, and lines stop. Leave it, and the malware may reach the machines. This page reads the firewall config and shows a third way: the smallest cut that keeps the malware out, and what the plant must do by hand.

**Live demo: [plant-cutoff-decision-desk-demo.tanglement.dev](https://plant-cutoff-decision-desk-demo.tanglement.dev)**

The plant, its firewall config and its costs are invented.

![Three choices with their cost, and the state of each line over the next 30 hours](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-cutoff-decision-desk/docs/screenshot.png)

## Try it

1. The page opens with **office-pcs** suspected. **Leave it connected** puts five plant systems in reach. **Pull the plug** costs $118,700 of production in 30 hours. **Smallest safe cut** changes three policies and no line stops. The page also says what the office loses.
2. Set **files2**, the file server, to **Suspected**. The cut moves to policy 12, at the plant's edge. The program push to the machines is lost, and one job appears under **By hand, in this order**, due before 08:10.
3. Set **mes2** to **Confirmed**. Labels and batch records are gone whatever you choose. **Bring back first** says which connection must be back by 15:10 and which by 19:10.
4. Set **People on site** to 1. The paper records now start too late, and heat treat stops for 45 minutes.
5. Press **Write the call note** for the text to read out, or **Copy the change** for the FortiOS commands.

## What it does

| Part | What it does |
|---|---|
| Malware on the IT side | Mark each system as clean, suspected or confirmed |
| Three choices | Plant systems in reach, lost production, policies changed, what else closes |
| The lines from | When each line stops, on a clock |
| By hand, in this order | Who does which job, and whether it is done before the line stops |
| Bring back first | The time each lost connection has to be back |
| where the malware can get to | Systems in reach, the way in, and what stays open |
| The firewall change | Commands to copy, and the way back |
| Your config and plant sheet | Paste or load your own files |

## Why it is built this way

- **The cut goes where it costs least.** With only office PCs suspected, the page blocks them from the servers and leaves the plant's own connections alone. It looks for the lowest loss first, then the fewest policies. With more than 12 policies in play, it finds a cut that needs each of its policies, perhaps not the fewest. The dollars cover the lines only, not the office work the cut interrupts.
- **The change is run before you see it.** The page executes its own commands on a copy of the config, then judges the result with the same code. If the plant can still be reached, you get an error and no advice. No real device is involved.
- **Doubt counts against you.** A policy with a user group, a time window or a port forward counts as open for the malware and as not proven for the plant. The page lists it under **Check first**.
- **Hands are limited.** Manual jobs share the people on site. The page tries each order for up to six jobs and keeps the one that loses least. Beyond six, the first due goes first.
- **It says what stays open.** Spreading means SSH, RPC, NetBIOS, file sharing, remote desktop and WinRM. A suspected server may still print labels, and the page names that open port.

![A confirmed production server: lines stop in the afternoon, and the restore order says by when](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-cutoff-decision-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[FortiOS config] --> I[Command interpreter]
  S[Plant sheet in YAML] --> P[Planner]
  I --> F[First-match policy check] --> P
  P -->|change commands| I
  P --> J[Loss, manual jobs, restore times] --> B[Page in the browser]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, PyYAML, uvicorn |
| Page | JavaScript, HTML and CSS without a build step |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn cutoff.main:app --app-dir src --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. Your files live in the browser tab and travel with each request. Take secrets out of a config first.
- **Config:** interfaces, zones, addresses, services, groups and IPv4 policies of one VDOM, up to 400 policies. VPN, NAT and routing are not read.
- **Assumption:** systems on one network can reach each other. Open sessions are not looked at.
- **Cost:** a line loses its hourly cost from the moment a lost connection can no longer be bridged. A line with a confirmed system of its own is down until the cleaning is done. The figures come from the plant sheet.
- **Tests:** the sample incident worked out by hand, each change taken back to the original config, and broken files.
- **Not included:** sign-in, detection of malware, a connection to a firewall.
