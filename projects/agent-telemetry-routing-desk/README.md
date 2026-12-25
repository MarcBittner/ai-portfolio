# Agent Telemetry Routing Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-telemetry-routing-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Engineers start running AI agents inside their build pipelines. Someone then has to decide how
those agents are traced, which logs the security team pays to keep, and which cluster problems
deserve an alert. This desk shows those decisions on a sample platform in a government cloud.

**Live demo: [agent-telemetry-routing-desk.demo.tanglement.ai](https://agent-telemetry-routing-desk.demo.tanglement.ai)**

The cluster, agent runs, logs and prices are invented. The app connects to no real cloud.

![One agent run, with the step that broke the trace marked in red](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-telemetry-routing-desk/docs/main.webp)

## Try it

1. The page opens on **1 · Follow an agent** with a run whose trace is broken. Each step is a bar. The red one lost the trace id and the agent's identity, and the line below names the service to fix.
2. Scroll to the list of runs and press **Open** on one marked "end to end" to compare.
3. Open **2 · Log routing**. Sending everything to the SIEM, the security team's log store, costs $3,234 a month. Press **tuned**, and it falls to $526 with the audit events still kept.
4. Press **audit-kept-local**. The check fails and shows 79 audit events missing from the SIEM. You can edit the rules and press **Evaluate**.
5. Open **3 · Cluster alerts** for three problem nodes, and **4 · Gov boundary** for the one exporter that sends data outside the government cloud.

## Screens

| Screen | What it does |
|---|---|
| Follow an agent | Shows a run from pipeline job to merge request, and marks where the trace broke |
| Log routing | Applies your rules to sample events and shows volume, cost and missing audit events |
| Cluster alerts | Lists eight nodes and the alerts that fire, each with its Prometheus expression |
| Gov boundary | Checks the address of each telemetry exporter and says what to change |

## Why it is built this way

- **A broken trace names the service.** A step after the first with a `None` parent or a new trace id counts as a break. A step linked to the wrong parent is not caught, as long as that parent is in the run.
- **Identity is checked apart from the trace.** The desk compares the identity on each step with the one the run started with. A run can read as connected and still show "no" for identity, so read both.
- **Audit events have their own check.** The result turns red when a rule sends one anywhere but the SIEM, even if the cost looks good. It relies on the level written in the event, so an audit event labelled as something else is missed.
- **The boundary check reads the host name.** It reads the host from a full URL and accepts three endings: `.azure.us`, `.usgovcloudapi.net` and `.cluster.local`. It looks at the configured address and does not watch real traffic.

![Log routing, with the monthly cost and the check on audit events](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-telemetry-routing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  G[Sample runs, events, nodes and exporters] --> A
  A --> C[Rules in core.py]
  C --> T[Trace and identity check]
  C --> R[Routing, cost and audit check]
  C --> L[Alert thresholds]
  C --> X[Boundary check]
  T --> A
  R --> A
  L --> A
  X --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its script inside and no build step |
| Data | Sample records in memory, with no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn agent_telemetry.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **No model:** the agent runs are generated records. The app calls no language model.
- **Routing:** the first matching rule wins. A rule can match on `service` and `level` and send to `siem`, `local` or `drop`. An event that matches no rule stays local.
- **Cost:** a flat price of $2.76 per GB sent to the SIEM, with the 1000 sample events scaled to about 39 GB of logs a day. It is a model and not a quote.
- **Alerts:** the expressions are shown for reuse. The app does not run Prometheus, and compares simple thresholds with a sample table.
- **Data:** the sample records come from fixed seeds and hand-written values, so the numbers are the same on each start.
- **Privacy:** there is no sign-in. The rules you type are evaluated and not stored.
- **Tests:** a missing parent step, routing presets, refused rules, the three alerts, the boundary check and the web routes.
- **Not included:** collecting real telemetry, setting up exporters, and a security compliance assessment.
