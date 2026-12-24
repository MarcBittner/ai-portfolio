# Identity Lifecycle Runbook Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://identity-lifecycle-runbook-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

People join, change jobs and leave, and their computer access often does not follow. This app is for
the team that has to fix that. It compares staff records with sign-in and cloud access, lists each
gap, and turns it into an ordered plan and a PowerShell script to review.

**Live demo: [identity-lifecycle-runbook-desk-demo.tanglement.dev](https://identity-lifecycle-runbook-desk-demo.tanglement.dev)**

All people, accounts and applications are invented, and no real directory is touched.

![The work queue with a leaver's plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-lifecycle-runbook-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The first leaver is already open, with six steps under **Plan** and the **PowerShell runbook** below. Press **Run plan (simulated)**: the person leaves the queue and the **Audit trail** records it.
2. Press the tile **Joiners without access** and click the row with id "E00063". Press **Run plan (simulated)**: refused, because the plan grants privileged access. Pick a name under **Approver** and press it again: done.
3. Press the tile **Unused admin access**. The first person holds an administrator right not used for over 90 days, and the plan removes only that.
4. Press **App sign-in checks**. Three of the five applications have findings, such as a certificate that expires in 12 days, each with a fix.

## Screens

| Screen | What it does |
|---|---|
| Joiners, movers, leavers | Tiles with counts, a work queue, the chosen person's access, plan and runbook, and the audit trail |
| App sign-in checks | Looks for missing MFA, expiring credentials, wildcard redirects and the implicit grant |

## Why it is built this way

- **A leaver is locked out first.** The plan starts with disabling the account and ending live sessions, then removes groups and cloud rights. Limit: this is the order of a plan. The simulation does not hold real sessions.
- **Old access goes before new access comes.** For someone who changes jobs, removals come before grants, so both roles are not held at once. Limit: this holds if the steps run in order.
- **A privileged grant needs an approver.** The server refuses the plan without a name from its approver list. Limit: there is no sign-in, so it does not prove who chose the name. Only the administrator and security admin rights count as privileged.
- **Running a plan twice changes nothing more.** Steps come from the current difference between record and access, so a finished person has no steps left. Limit: tested in the simulation, not against a real directory.
- **Admin rights unused for over 90 days are flagged.** The plan removes those rights and leaves the rest. Limit: a right with no last-used date is not treated as unused.

![A person who left, after the plan ran: six steps applied, nothing left to do](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-lifecycle-runbook-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Planner: compare record, role and access]
  P --> R[PowerShell runbook text]
  P --> X[Simulated run]
  X --> S[(People and audit trail in memory)]
  S --> P
  A --> C[Application checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Planner | `lifecycle.py`, written rules and no model |
| Runbook | Text that uses Microsoft Graph PowerShell and AWS.Tools cmdlets |
| Data | Generated people in memory, no database |
| Page | One HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/identity-lifecycle-runbook-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/uvicorn idlife.api:app --port 8080
```

## Technical details

- **Data:** 2,400 people from a fixed seed, with five roles, four cloud accounts and a fixed "today" of 11 January 2027.
- **Gaps:** an end date in the past makes someone a leaver, even if the staff record still says active.
- **Runbook:** generated text with quotes in names escaped. It has not been run against a real tenant.
- **Handler:** `lambda_handler` takes one person as JSON and returns the plan. The web app calls it directly, and the project does not deploy it.
- **Privacy:** there is no sign-in. All visitors share one state in memory. **Reset sample data** or a restart restores it.
- **Tests:** the four kinds of gap, repeat runs, step order, the approver rule, quoting and the application checks.
- **Not included:** connections to Entra ID or AWS, scheduled runs, and saved data.
