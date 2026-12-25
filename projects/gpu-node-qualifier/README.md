# GPU node fault checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-node-qualifier.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People who run clusters of graphics card (GPU) servers need to know which machine is broken
before it ruins a long job. This app reads each server's health readings and logs, names the
fault with its evidence, and proposes a repair.

**Live demo: [gpu-node-qualifier.demo.tanglement.ai](https://gpu-node-qualifier.demo.tanglement.ai)**

The cluster, its readings and its job names are invented. No real machine is touched.

![Findings table and fleet overview](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-node-qualifier/docs/main.webp)

## Try it

The demo is shared by visitors. Press **Reset** first.

1. Press **1. Qualify the cluster**. It reports 5 findings on 5 of 8 nodes, each with numbers and log lines.
2. Press **Propose** on the first finding, then **Apply (simulated)**. It is refused because nobody has approved. Press **Approve**, then **Apply (simulated)** again.
3. Press **3. Try draining a whole rack**. The change is blocked: it would leave 50% of nodes out of service.
4. Press **Load application-error sample**, then **Decode**. The verdict is that the cause is an application or harmless.
5. Press **4. Show the eval** for recall, precision, the safety gates and two faults the rules miss.

## What it does

| Part | What it does |
|---|---|
| Try this | Four numbered buttons that run a tour, and **Reset** |
| Fleet | One box per node with rack, state, driver, firmware, highest GPU temperature and jobs |
| Findings | Node, fault class, severity, evidence and an explanation, plus notes on what was looked at and left alone |
| Proposed change and approval | The change, how many nodes and jobs it affects, and approve, reject and apply |
| Xid decoder | Reads pasted NVIDIA kernel log lines and says hardware, application or harmless, or inconclusive |
| Audit log | Each proposal, block, approval, rejection and apply with a time |
| Eval | Scores the rules on the seeded cluster and on generated ones |

## How the AI is kept honest

- **Rules, not a model, decide the fault class, the severity and whether a drain is allowed.** They are fixed thresholds and tables in the code. The limit: two built-in cases below the thresholds are reported as healthy.
- **A model reply is checked for the node id and, where there is one, the GPU number.** The limit: this is a plain text match, so wrong advice passes, and a digit anywhere in the reply can satisfy the number check.
- **A change cannot be applied without approval.** The server answers with a refusal. The limit: there is no sign-in, and the approver's name is whatever the caller sends, up to 40 characters.
- **A change that would leave more than 40% of nodes out of service is blocked.** Nodes already drained count, and the check runs again at apply. The limit: it counts nodes, not running jobs.

![Proposed change with its blast radius](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-node-qualifier/docs/after.webp)

The model is optional. Tick the box on the page to have it word the top finding. It needs `LLM_GATEWAY_URL` to point at a gateway; without it the box is greyed out.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Fault rules]
  A --> X[Xid decoder]
  A --> C[Change store: limit, approval, log]
  A --> E[Eval]
  A -.optional.-> G[Model gateway]
  F[Invented fleet] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional chat completions gateway, called with urllib |
| Tests | pytest, with the FastAPI test client |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and a shell. Run these from the repository root, then open http://127.0.0.1:8031.

```bash
cd projects/gpu-node-qualifier
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Privacy:** state is in memory and shared by visitors. If a gateway is set and the box is ticked, the node id, fault class, GPU number, up to four evidence lines and the visitor's address are sent to it.
- **Thresholds:** 85 C or hardware thermal slowdown, 1000 NVLink CRC errors on a link, any uncorrectable memory error or failed row remap, PCIe width 0, and any image field that differs from the manifest. A narrower but working PCIe link is not flagged, and corrected memory errors alone raise no finding.
- **Xid codes:** the table holds nine codes. Pasted text with only unlisted codes is inconclusive.
- **Data:** 8 nodes of 8 GPUs in two racks, generated in `data.py`, with five planted faults and two harmless decoys.
- **Eval:** the seeded cluster plus 40 generated fleets, safety gates and two hard cases. The cases were written alongside the rules, so this guards against regressions and is not a benchmark.
- **Failures:** if the gateway refuses the connection or returns an error status, the rule text is shown.
- **Not included:** real DCGM, IPMI or Redfish calls, and reimaging.
