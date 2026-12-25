# Cloud cutover gate: move traffic in steps and check each one

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-cutover-slo-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A healthcare platform is moving its services from its own servers to AWS, and the people
using them should not notice. This app shifts a simulated share of traffic, compares the new
side with the promised speed and uptime, and says proceed, hold or roll back.

**Live demo: [aws-cutover-slo-gate-demo.tanglement.dev](https://aws-cutover-slo-gate-demo.tanglement.dev)**

All services and traffic are invented. Nothing calls AWS.

![Migration board with a rolled back search service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-cutover-slo-gate/docs/main.webp)

## Try it

1. Open the page. Clinical evidence search is selected. Press the blue button, "Shift 5% to AWS and check 1 hour". The banner reads ROLL BACK at 5%, and says AWS is spending error budget 90 times faster than allowed.
2. Scroll to **Distributed trace of one AWS request**. Twenty four amber database queries cross the link back to on-premises, one per search result.
3. Press **Post-incident review draft** to read a timeline, cause and corrective actions. Press **Prometheus alert rules** to read the alert rules for this service.
4. Press **Roll back to on-premises**, then the button that starts "Apply fix". Press the shift button four times. Each step reads PROCEED and the service ends fully on AWS.
5. Press **Member report export** in the board, then the shift button. It reads HOLD, because too few requests reached AWS to judge.

## What it does

| Part | What it does |
|---|---|
| Migration board | Lists the services with their targets, budget left, share on AWS and last decision |
| Shift button | Runs one simulated hour at the share the button names: 5, 25, 50 or 100 percent |
| Burn rate table | Shows how fast AWS spends its error budget over 1 hour and 5 minutes |
| Distributed trace | Draws one modelled request, with calls to on-premises in amber, or red when they fail |
| Terraform change | Shows the weight of the last run as a variables file for the Route 53 records |
| Post-incident review draft | Writes a draft review for a step that was rolled back |

A command line version runs one step. It exits with 0 on PROCEED and 1 on HOLD or ROLL BACK.

## Why it is built this way

- **Slowness alone can roll a service back.** Latency has its own target next to availability, so the slow search fails while its errors stay normal. Limit: the slow share is estimated from a sample of up to 120 requests a minute.
- **A rollback needs two windows to agree.** The 1 hour burn rate (so far) and the 5 minute burn rate must both reach 14.4 at the same minute. Limit: it looks from minute 5 onwards, so an early spike that has already ended can still roll the step back.
- **Quiet traffic is not a pass.** With fewer than 1000 requests on AWS and no alert, the step reads HOLD. Limit: after a hold below 100 percent, the page still offers the next, larger share.
- **A pipeline can use the same gate.** `python -m cutovergate` calls the same function as the page and exits 1 on hold or roll back. Limit: it judges one step and does not remember the steps before it.

![Burn rates and the trace of a slow search request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-cutover-slo-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Command line] --> G
  A --> G[Traffic simulation and gate]
  G --> S[Burn rate arithmetic]
  A --> F[Alert rules, weight change, review draft]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, one static page with no build step |
| Gate | Plain arithmetic in `slo.py`, traffic from a fixed seed in `canary.py` |
| Infrastructure files | Terraform for weighted Route 53 records, alert rules in `monitoring` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/aws-cutover-slo-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn cutovergate.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** four invented services. Traffic is generated from a seed made of the service, the share and the fix, so a run can be repeated.
- **State:** the board lives in the browser. A reload or **Reset board** starts over.
- **Order of steps:** the API and the command line accept any of the four shares directly.
- **Hold rules:** with no page alert, a step also holds when less than 20% of the 30 day availability budget is left.
- **Alert rules:** `monitoring/slo-rules.yml` holds page and ticket rules for each service. A test fails if the file differs from the generator. The simulation covers one hour and does not run the 6 hour ticket rules.
- **Endpoints:** `/health` for health checks; `/metrics` gives each service's 5% step, before any fix, as Prometheus text.
- **Tests:** they cover the arithmetic, both faults and fixes, the low traffic hold, exit codes, the API and the Terraform steps.
- **Not included:** the Terraform has not been applied here, no Prometheus server runs, and the traces are modelled, not collected.
