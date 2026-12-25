# Turn failed backups into ranked tickets

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://noc-backup-ticket-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer starts the shift with last night's backup results for several customers. Some
failed, and some customers can now lose more work than they agreed to. This app ranks those
jobs, lists the first checks and writes the update to the customer.

**Live demo: [noc-backup-ticket-desk-demo.tanglement.dev](https://noc-backup-ticket-desk-demo.tanglement.dev)**

All customers, systems and results are invented.

![The ticket queue with one ticket open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/noc-backup-ticket-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The queue shows six tickets, three of them P1.
2. Press the first ticket, the patient database, then **Close ticket**. It is refused and lists what is still needed.
3. Tick the first box under **First checks**, type what you found in **What you did and found** and press **Escalate**. The ticket becomes escalated.
4. Press **Record update as sent**, tick the other two boxes, type a closing note and press **Close ticket**. The ticket becomes resolved.
5. Press **Shift handover** for the open tickets, their next customer update and the last note on each.

## What it does

| Part | What it does |
|---|---|
| Ticket queue, worst first | Lists jobs that need work, by priority and hours past the agreed limit. Closed tickets stay, marked resolved |
| First checks | The checks for this kind of failure |
| Escalation | Who must be involved and why |
| Ticket note | Adds a note, escalates or closes |
| Customer update | A written message for the customer, recorded as sent by you |
| Change plan | Steps to implement, validate, communicate and roll back, for some kinds of problem |
| Shift handover | A text summary of open tickets |

## Why it is built this way

- **Age of the newest good copy drives priority.** A job past its agreed recovery point ranks above one inside it. With repeated failures or a nearly full store, it is P1.
- **Closing needs the work recorded.** The server wants each first check ticked and a note, plus escalation and a customer update where the ticket calls for them. It trusts what you tick.
- **The text is templates.** No model is used, so the same job and state give the same message.
- **A successful job can still open a ticket.** It does when the backup store is at least 90% full or no restore was tested for more than 90 days.

![A ticket refusing to close and listing what is missing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/noc-backup-ticket-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI service]
  A --> D[Ticket states per browser]
  D --> R[Priority and text rules]
  R --> J[Invented job results]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with plain script |
| State | In memory, one queue per browser |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/noc-backup-ticket-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn nocdesk.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Priority:** P1 is past the recovery point with two or more failed runs or a store at least 90% full. P2 is past the point, or has a store at least 90% full. P3 is the rest.
- **Sessions:** a cookie picks your queue. The newest 500 queues are kept, and a restart clears them.
- **Interface:** API pages are at `/docs`.
- **Data:** eight jobs for four customers, written by hand.
- **Not included:** any link to backup, monitoring or mail products, sign-in and sending messages.
