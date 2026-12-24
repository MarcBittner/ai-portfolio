# Last Day Access Cut-off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://last-day-access-cutoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When someone leaves a care company, IT blocks the account and ticks the checklist. Open sessions, shared passwords, export keys and mail forwarding can still reach member records for days. This tool shows one IT person what is still open, and in which order to close it before a limit.

**Live demo: [last-day-access-cutoff-demo.tanglement.dev](https://last-day-access-cutoff-demo.tanglement.dev)**

All people, apps and numbers are invented.

![The checklist is done, and six ways into member records are still open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/last-day-access-cutoff/docs/screenshot.png)

## Try it

1. Read the first screen. The checklist is done at 5:08 pm, but 6 ways into member records stay open, and 5 have no end date.
2. Press **Build the cut-off plan**. Everything will be closed by 5:43 pm. Each step says why it comes when it does.
3. Press **Start the cut-off**, then **Done**, then **It failed** on the shared password. That step moves to 5:43 pm, the others go first, and the new end is 5:53 pm.
4. Press **Do the rest as planned**, then **Load the next morning's log**. An export key was used at 2:10 am, after it was called closed. Press **Reopen this way** and the step is planned again.
5. Press **Reset sample data**, open **Cut-off plan** and set **Member records closed within** to `30 min`. One person cannot make it, so the plan names the two steps to give to a second person.

## What it does

| Part | What it does |
|---|---|
| Today's checklist | When each way in really closes if only the ticked steps are done |
| Cut-off plan | Handovers before leaving, steps in order, what breaks, and what must wait |
| Check it against the log | Compares claimed closings with access log lines, and finds ways in that nobody listed |
| Tell the security lead | A status message, a CSV record and a PowerShell runbook |
| What to change before the next one leaves | Tries each setting, plans again, and shows work saved and exposure |
| Your own list | Takes your apps as CSV. **Edit** changes one row |

## Why it is built this way

- **Blocked is not closed.** Each way in has its own rule. An app stays open until its session ends or its user is removed. A shared password works until it is changed. An offline laptop is never called wiped.
- **The order protects most members first.** The main account is always first. After that, steps are sorted by members per minute of work. A test compares this with every possible order on 60 random lists.
- **Handovers compete with the limit.** Set **Time to hand over before that** to none. The plan still moves the phone number first, but does the reminder export after the cut, and says for how long reminders stop.
- **A tick is not proof.** A way counts as proven only when the last log line after leaving is a refusal or a removal. No line means no proof.
- **Less work can mean more risk.** Automatic removal can take longer than a step by hand, so the settings table shows both numbers.

![The log shows a key in use after it was called closed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/last-day-access-cutoff/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Sample or your CSV list] --> M[Closing rules]
  M --> P[Planner]
  P --> R[Run: done, failed, reopened]
  R --> P
  G[Access log lines] --> C[Log check]
  R --> C
  C -->|still in use| R
  P --> O[Message, record, runbook]
  S[FastAPI] -->|page files only| B[Browser runs all of this]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, uvicorn: page files and `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn lastday.main:app --port 8080
```

## Technical details

- **Privacy:** lists and logs stay in the browser tab. The content security policy blocks every outgoing request from the page. Closing or reloading the tab forgets everything.
- **Worst case:** the last session is assumed to start just before the block. The product times in the sample are assumptions. Check your own and edit the rows.
- **Exposure:** members times hours, added up per way in. A member reachable in two ways counts twice.
- **After a failure:** a failed try costs its planned minutes, and the step waits 30 minutes. The order is then a rule, not a proven best.
- **Runbook:** uses Microsoft Graph, Exchange Online and GAM commands, and asks you to confirm steps done by hand. It has not been run against a tenant.
- **List limits:** 40 rows, 6 handovers by IT, 5,000 log lines, 1 MB files.
- **Not included:** connections to real systems, sign-in, saved history, onboarding, and any verdict on whether an event is a reportable breach.
