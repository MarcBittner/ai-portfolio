# Backup Path Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://backup-path-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Every important network box has a stand-in, and the stand-in is often set up slightly wrong. Nobody notices until the
night the main box is switched off. This app reads the configs, takes each box away on paper, and says whether tonight's
maintenance may start, what would break, and which config lines fix it.

**Live demo: [backup-path-rehearsal-demo.tanglement.dev](https://backup-path-rehearsal-demo.tanglement.dev)**

The network, its addresses and its services are invented.

![Tonight's windows, with the core switch upgrade marked NO-GO](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/backup-path-rehearsal/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The core switch window `ce-a1` is **NO-GO**: storage replication stops, and tenant VMs can suddenly reach hypervisor management.
2. Press **Work out the fix**. Four config changes appear, each with the line that proves it. Two of them, about packet size, were hidden behind the first one.
3. Press **Put these changes into the configs**. The window turns **GO**. Press **Write the runbook** for the checks, the commands that move traffic away, and the way back. It warns against moving `edge-a1` by hand.
4. Click `edge-a1` in the windows table, press **Work out the fix**, then **Put these changes into the configs**. It is still **NO-GO**, because the carrier takes `isp-2` down at the same time.
5. Press **Move to 00:30**. All four windows are **GO**.

## What it does

| Part | What it does |
|---|---|
| Tonight's maintenance windows | Verdict and reason per window. Change a start time or press **Add window** and it is judged again |
| Services | What must work and what must stay blocked, before and during the window |
| Path | The network drawn from the cabling, with the chosen service's route and each hop's reason and config line |
| Runbook | Checks, drain commands, stop conditions and way back, with **Download runbook** |
| Configs, cabling and services | Edit any file and press **Check my edit**, or press **Start with my own network** and **Open config files** |

## Why it is built this way

- **It follows packets, not checklists.** Each service is sent there and back through bundles, spanning tree, VLANs, VRRP, routes, filters, NAT and VPN. So it finds a lost reply, or a link where a ping passes and a 9000 byte packet does not.
- **A failure can also be an open door.** Services marked `expect: blocked` fail when the stand-in lets them through. An up/down check would miss that.
- **No fix is offered on trust.** Each change goes into a copy of the configs and the rehearsal runs again. Changes that harm normal running, or that the window passes without, are dropped. If the carrier's circuit is the limit, it says so.
- **The runbook is rehearsed too.** Drain and restore commands are applied to the configs. A drain step that would cut a service is left out, with the reason.
- **It admits what it cannot read.** A config line that could matter and is not modelled turns GO into **CHECK BY HAND**.

![The runbook for the core switch, with the step it refuses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/backup-path-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps the files] -->|files with every request| A[FastAPI]
  A --> P[Readers: Junos, CloudEngine, ASA]
  P --> S[Network state with boxes down]
  S --> T[Packet trace per service]
  T --> V[Verdict per window]
  V --> R[Repair search]
  V --> K[Runbook]
  R -->|changed configs| P
  K -->|drained configs| P
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Uvicorn, PyYAML |
| Front end | Plain JavaScript modules, HTML and CSS, no build step |
| Data | None on the server |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
python -m uvicorn backuppath.main:app --port 8080
pytest -q
python -m backuppath src/backuppath/sample   # for a pipeline: exit code 1 on a NO-GO
```

## Technical details

- **Privacy:** files live in the browser's storage and are sent with each request. The server stores nothing, so visitors cannot affect each other and a restart loses nothing.
- **Limits:** 400 kB of files, 30 devices, 40 services, 12 windows. A rehearsal that takes too long is stopped with a message.
- **Modelled:** LACP, one spanning tree, VLANs, MTU, VRRP with interface tracking, ASA failover, static routes, OSPF, Junos BGP with policies, filters, ASA NAT and IPsec crypto maps.
- **Not modelled:** IPv6, VRFs, EVPN/VXLAN, multi-chassis bundles, policy routing, BGP on CloudEngine, dynamic routing on ASA, link load and convergence time. OSPF areas count as one area for route choice.
- **Not compared with real devices:** the expected results in the tests were worked out by hand from the sample configs. The app never connects to a device.
- **Tests:** each failure type, the repairs, refused repairs, the runbook's drain and restore, wrong input and simultaneous visitors.
