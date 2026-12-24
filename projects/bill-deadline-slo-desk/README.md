# Bill Deadline SLO Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bill-deadline-slo-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company with many sites pays a service to read, check and pay its utility bills. When that service
breaks, bills go past due, late fees pile up, and power or gas can be cut off. This desk shows the
person who runs reliability which bills are at risk, which fault causes it, and who is on call.

**Live demo: [bill-deadline-slo-desk-demo.tanglement.dev](https://bill-deadline-slo-desk-demo.tanglement.dev)**

The bills, sites, engineers and incidents are invented.

![Seven stuck bills at the top, the open incident, and the service levels of four stages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bill-deadline-slo-desk/docs/main.webp)

## Try it

Visitors share one copy of the data, so press **Reset sample data** first.

1. The box at the top says that 7 bills due within 48 hours are stuck, with the unpaid sum and the late fees. The **Pay** card is marked **page**.
2. Under **Open incident**, pick a name in **Incident commander** and press **Take command**. Then press **Fail over to backup bank connection**. The top box turns green, and **Pay** drops from **page** to **ticket**.
3. Press **Resolve incident** with the fields empty. The desk refuses and names what is missing.
4. Fill **Root cause** and **Follow-up action**, choose an **Owner**, and press **Resolve incident** again. The incident joins the **Incident record**, and the mean time to recover goes from 135 to 131 minutes.
5. Under **On-call load this week**, press **Give tonight to** beside another engineer. The shift moves away from the one marked **overloaded**.

## What it does

| Part | What it does |
|---|---|
| Open incident | Leads from a named commander through the fix to a written cause |
| Service levels by pipeline stage | Error budget left, burn rate and alert level for capture, validate, pay and audit |
| Bills waiting, by due date | Amount, hours left, state, and a mark where a shutoff notice exists |
| On-call load this week | Pages and night pages per engineer, and a handover for tonight |
| Incident record | Causes, follow-up actions, owners and mean times |
| Alert rules as Prometheus YAML | The same targets as rules for a monitoring system |

## Why it is built this way

- **Bills at risk come first.** A burn rate does not tell anyone what a customer will lose, so the page starts with stuck bills, their sum and the sites that could be shut off. Limit: it counts bills due within 48 hours. In the sample, a stuck bill with a shutoff notice due in 50 hours is not in that count.
- **An alert needs two time windows.** `slo.py` raises one only when a long and a short window both burn too fast, so the page alert ends soon after the fix. Limit: the data is hourly, so windows under an hour read the latest hour.
- **The fix waits for a named commander.** The server refuses the runbook until someone has taken command. Limit: there is no sign-in, so anyone can pick any name in the list.
- **An incident closes with a cause, an action, an owner and a date.** The server names the missing fields. Limit: it checks that they are filled, not that they make sense.
- **Tired engineers do not get the night shift.** The handover refuses an engineer with four or more night pages this week. Limit: it does not take someone off a shift by itself. The overloaded engineer stays on call until you press a button.

![The incident after the fix, with the fields that must be filled before it can close](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bill-deadline-slo-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[world.py: bills, incidents, on-call] --> M[(State in memory)]
  W --> S[slo.py: budgets, burn rates, alerts]
  S --> R[Alert rules as YAML]
  W --> C[Metrics page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One static HTML file |
| Data | Sample data from a fixed seed, held in memory |
| Output | Alert rules at `/rules.yaml`, counters at `/metrics` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Start in the root of the repository.

```bash
cd projects/bill-deadline-slo-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn billdesk.api:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there are no accounts. Visitors see and change the same data, including what others type into the incident fields. It goes back to the sample on restart.
- **Windows:** a page needs a burn above 14.4 over 1 hour or above 6 over 6 hours. A ticket needs a burn above 1 over 72 hours. The error budget covers 30 days.
- **Rules:** the YAML holds 12 alert rules, three for each of the four stages, made from the targets the page uses.
- **Data:** 12 bills, four incidents, five engineers, and a clock that stands still at 12 March 2030.
- **Tests:** the budget arithmetic, the two windows, the YAML, the incident steps and the handover.
- **Not included:** a running Prometheus, real paging, a real bank connection, and storage.
