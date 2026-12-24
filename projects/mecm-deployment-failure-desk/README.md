# MECM deployment failure desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mecm-deployment-failure-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
[![PowerShell](https://img.shields.io/badge/PowerShell-5391FE)](https://learn.microsoft.com/powershell/)
![Qwen2.5](https://img.shields.io/badge/model-Qwen2.5_fallback-615CED)

When a patch or a reimage does not reach a hospital PC, an endpoint engineer has to find the
broken link among many servers and settings. This app walks one PC through that chain, names the
first link that fails, shows the fix, and holds the next patch ring until earlier rings are healthy.

**Live demo: [mecm-deployment-failure-desk-demo.tanglement.dev](https://mecm-deployment-failure-desk-demo.tanglement.dev)**

The health system, its PCs, servers and log lines are invented. Nothing touches a real MECM site.

![A PC whose subnet is in no boundary, with the chain of checks and the client log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mecm-deployment-failure-desk/docs/trace.webp)

## Try it

1. Open the page. The **Failure queue** groups the failing PCs by root cause, and **CIC-IMG-0001** is already traced: its subnet matches no boundary.
2. Read **Fix**: how many PCs one change clears, the risk and the PowerShell. Press **Draft change request**, then **Draft with a model** and read the line under the buttons, which says who wrote the summary.
3. Press **Approve and apply (simulated)**. The boundary check turns to ok, the next broken link shows (a maintenance window that is too short), and the queue shrinks.
4. Type `NVH-LAB-0003` and press **Trace this PC**. Open **query and rows** on a check. The reimage fails because a driver package was never sent to that distribution point.
5. Press **Trace** on each queue row and approve each fix. When the queue is empty, every row under **Patch rings** reads healthy. **Reset site** starts over.

## Screens

The app is one page.

| Part | What it does |
|---|---|
| Failure queue | Failing PCs grouped by root cause, with error code and an example PC |
| Trace | Client health, boundary group, management point, distribution point, software update point, maintenance window |
| Fix | Scope, risk, a filled PowerShell script, a change request and an approve button |
| Patch rings | IT pilot, registration, nurse stations, then imaging and lab, with compliance and client health |
| Sites and Approvals | Compliance by hospital or clinic, and what was approved in this visit |

## Why it is built this way

- **The first broken link is reported, and later ones are marked not reached.** A PC with two faults shows the second after the first is fixed. This stops at the order coded here, which is not the only order an engineer could use.
- **One cause is fixed for the PCs that share it.** The count comes from running the same checks over the site's PCs. It counts a PC under its first fault alone.
- **A model may word the change summary, and code checks it.** A draft with an error code, server name or number that is not in the evidence is replaced by code's own sentence. The check does not judge whether the wording is otherwise right.
- **Scripts support -WhatIf.** Each script declares it, so a person can preview a change. They have not been run against a real site.
- **A ring waits for the rings before it.** It needs 95% installed and 97% of clients active. The thresholds are fixed in the code.

![A reimage that fails on a missing driver package, with the SQL behind a check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mecm-deployment-failure-desk/docs/osd.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> D[(In-memory SQLite site)]
  A --> C[Chain checks and patch rings]
  C --> P[PowerShell script templates]
  A -->|facts only| M[Model gateway]
  M -->|draft| G[Summary check]
  G --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Data | SQLite in memory, tables shaped like a few Configuration Manager database views |
| Fixes | PowerShell using ConfigurationManager, CIM and IIS commands |
| AI | A shared gateway, answering with a small Qwen2.5 fallback model; optional |
| Tests | pytest for the checks and API, and a Playwright walk of the page |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn mecmdesk.api:app --app-dir src --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible server to show the model button. The browser walk
is `python tests/walk_ui.py http://127.0.0.1:8080 <folder>` and needs Playwright with Chromium.

## Technical details

- **Data:** 313 invented PCs at four locations, built the same way on each start. Six faults are planted.
- **Not included:** no management point fault is planted, and there is no connection to a site server, Active Directory or WSUS.
- **Logs:** lines are written in the style of the client logs. They are not captured from a real client.
- **State:** each browser tab gets its own copy of the site, kept in memory for up to 200 visitors. A restart clears it.
- **Privacy:** no sign-in and no personal data. The model is sent the fault, a count, one invented PC name, the script name and the risk.
- **Apply:** approving changes the invented site only. No script is executed.
