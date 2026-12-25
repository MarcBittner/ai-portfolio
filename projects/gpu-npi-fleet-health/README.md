# GPU qualification gate and fleet health

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-npi-fleet-health.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that buy graphics cards (GPUs) by the rack need to know which new ones are bad before
they go into service, and which working ones are starting to fail. This app compares both
with a set of known-good cards and writes a ticket with an owner and a next step.

**Live demo: [gpu-npi-fleet-health.demo.tanglement.ai](https://gpu-npi-fleet-health.demo.tanglement.ai)**

All hardware, readings and lots are invented.

![A qualified lot with its systemic finding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-npi-fleet-health/docs/main.webp)

## Try it

1. Press **1. Qualify lot A**. The lot is accepted with holds: 17 of 24 GPUs pass, three need a firmware reflash, two a retest and two fail.
2. Press **2. Open the ticket for the bad-memory GPU**. The ticket for g15 names the owner, the evidence, the next step and a timeline.
3. Press **3. Qualify lot B**. The lot is rejected: 6 of the 8 GPUs in one rack have memory errors.
4. Press **4. Scan the production fleet**. One GPU losing speed is flagged on day 8. The fixed floor check alone would have fired on day 10. Another has a burst of memory errors.
5. Press **5. Show the eval** for recall and precision on random lots, the gates and a known miss.

## What it does

| Part | What it does |
|---|---|
| Baseline | Shows the median and limits of each metric, learned from 32 reference units |
| Burn-in gate | Gives each GPU of a lot pass, reflash, retest or fail, then a verdict for the lot |
| Triage ticket | Class, owner, evidence, next step, timeline and a summary for one flagged GPU |
| Production fleet health | Level, trend and memory-error checks on 40 GPUs over 14 days |
| Eval | Scores the rules and shows one case they let through |

## How the AI is kept honest

- **Rules, not a model, set the class, the owner and the lot verdict.** The optional model writes only the summary. The limit: the faults and the rules were written together on invented data.
- **A model summary is checked for the GPU id, the fault word and its digits before it is shown.** It must contain the id and the first word of the fault class, and its numbers must be written as in the ticket. Otherwise the rule-written summary is shown with a label. The limit: this is a text match. It does not check the advice or how digits are combined, and a number spelled as a word passes.
- **Most performance limits are learned from good units, not typed in.** Each is the median plus or minus a multiple of the spread, with a minimum spread. The limit: the throttle share, the variation between runs and uncorrectable errors use fixed rules, and firmware must equal that of the good units.
- **A trend check can flag a slowing GPU before it drops below the floor.** It fits a line to the last seven readings. The limit: the line must imply a drop of more than 2% and fit well, so a noisy decline can be missed.

![A triage ticket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-npi-fleet-health/docs/after.webp)

Tick the model box to ask for a model summary. It needs `LLM_GATEWAY_URL`; without it the page says no model answered.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Invented readings] --> L[Baseline]
  L --> Q[Burn-in gate]
  L --> F[Fleet checks]
  A --> Q
  A --> F
  A --> T[Tickets]
  T -.optional.-> G[Model gateway]
  A --> E[Eval]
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

Needs Python 3.11 or newer and a shell. Run these from the repository root, then open http://127.0.0.1:8032.

```bash
cd projects/gpu-npi-fleet-health
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Privacy:** if a gateway is set and the box is ticked, the GPU id, class, state, owner, up to four evidence lines, the timeline and the visitor's address are sent to it.
- **Lot rule:** a lot is rejected when three or more hardware failures make up at least half of a rack, or when fails and retests reach 25% of the lot. Three or more cards classed as stale firmware become one finding.
- **Cause order:** memory is checked first, then heat, firmware, speed and variation, and the first match gives the class. So a throttled card is not also reported as slow.
- **Data:** two seeded lots of 24 GPUs and a fleet of 40, generated in `data.py`.
- **Eval:** on 40 random lots, one healthy GPU of 834 is flagged, and the gate allows up to 0.5%. This is a regression guard, not a benchmark.
- **Failures:** if the gateway refuses the connection or returns an error status, the rule summary is shown.
- **Not included:** real DCGM, IPMI or Redfish readings, and no ticket system.
