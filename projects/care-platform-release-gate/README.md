# Care Platform Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-platform-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team running software for behavioral health care has to ship changes without breaking crisis
alerts or screening forms. This board says, for each service, whether the waiting change should
ship, go to a few users first, or wait.

**Live demo: [care-platform-release-gate-demo.tanglement.dev](https://care-platform-release-gate-demo.tanglement.dev)**

All services, incidents and chores are invented.

![The release board with a decision for each service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-platform-release-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Care team worklist** reads SHIP and **Crisis escalation alerts** reads HOLD.
2. Under **Record an outage**, leave the worklist, 15 bad minutes and "Expired API certificate", then press **Record outage**. The worklist turns to HOLD, and the certificate is listed under **Failures that keep coming back**.
3. Press **Draft postmortem** beside the SQL Server blocking row. It shows 3 incidents, 335 bad minutes, 78% of the error budget and the questions still open.
4. Under **Manual work to remove**, press **Mark automated** beside the compliance audit task. Monthly manual hours fall from 31.2 to 22.2.
5. Press **Show Terraform** on a service to read its objective and two alerts as code.

## What it does

| Part | What it does |
|---|---|
| Waiting change | Shows each service's target, budget left or "overspent", and decision with the reason |
| Record an outage | Adds bad minutes and a cause, then recalculates the board |
| Failures that keep coming back | Groups repeated causes and drafts a postmortem |
| Manual work to remove | Counts monthly hours of chores and tracks the ones marked automated |
| Show Terraform | Writes a Datadog objective and alerts for a service |

## Why it is built this way

- **The decision is plain arithmetic, not a model.** It uses the target, bad minutes in the 30 day window, burn over the last hour and whether the change is a fix. Limit: there is no clock, so a recorded outage counts toward "last hour", up to 60 minutes, until the data is reset.
- **A reliability fix is not frozen out.** When the budget is spent or burning fast, a change marked as a fix is advised to reach 5% of users first. Limit: the mark comes from the sample data, nobody checks it, and nothing is deployed.
- **The alert code takes its target from the same value as the board.** The burn rates of 14.4 and 6 are shared too. Limit: it is text that has not been applied to an account, and the board judges both rates over one hour while the slower alert looks over six.
- **A cause repeated on one service is grouped for a postmortem.** The draft lists the incidents and leaves the root cause and permanent fix for the team. Limit: the text must match, capitals included, and a recorded incident drops out after 20 newer ones.

![A service on hold after an outage, with the repeated cause below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-platform-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Store in memory]
  D[Sample data in code] --> S
  S --> R[Budget rule]
  A --> T[Alert code writer]
  T --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| State | In memory |
| Alert code | Text for the Datadog provider |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Then open port 8080 on your machine.

```bash
cd projects/care-platform-release-gate
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn releasegate.api:app --port 8080
```

## Technical details

- **Rule:** the board holds when the last hour burns the budget at 14.4 times the steady rate, or the budget is spent. A marked fix gets the few-users advice instead. Below half the budget, or at a burn of 6, a change also goes to a few users first.
- **Privacy:** there is no sign-in. State is shared by all visitors, so other visitors can read a cause you type, and anyone can reset the board. A restart also resets it.
- **Input:** bad minutes must be 1 to 600. A cause is checked for 3 to 80 characters before the spaces at its ends are trimmed, so it can be stored shorter, or empty.
- **History:** the sample incidents are kept, plus the last 20 recorded.
- **Chores:** marking a task automated changes its label and the monthly totals, and runs nothing. The repository has an example script for restarting a stuck application pool, which the app does not run.
- **Tests:** pytest, with no outside service needed.
- **Not included:** live monitoring data, a database and deployment of any change.
