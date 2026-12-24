# Many Tickets, One Fault

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://many-tickets-one-fault-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

On a bad morning the office IT person gets fifteen tickets: a missing drive, a dead desk, a copier that will not scan.
Working them one by one costs the morning, because most share a few network faults. This app is for the person who runs both
the helpdesk and the switches. It reads the tickets next to the switch logs, finds those faults, and tests each fix on a copy first.

**Live demo: [many-tickets-one-fault-demo.tanglement.dev](https://many-tickets-one-fault-demo.tanglement.dev)**

The office, people, tickets and switches are invented. The app never connects to a device.

![Fifteen tickets sorted into five network faults, with the switch ports they stop](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/many-tickets-one-fault/docs/screenshot.png)

## Try it

1. The first screen says "13 tickets come from 5 network faults." Press **Open fault** A. The path of one desk stops at the uplink, and line 44 of `core-sw1.log` proves it.
2. Press **Rehearse the usual shortcut**. The answer is "Do not type this": 10 desks come back, but 8 phones and 2 printers stop, and the switch itself goes out of reach.
3. Press **Rehearse the suggested fix**. One more word, `add`, and it is "Safe to type". The rollback is written and tested too.
4. Press **Apply to this copy**. Four faults are left, and six tickets now say **Answer it**. Click one for a reply to copy.
5. Open fault **C** and press **Rehearse the usual shortcut**. Scanning works again, but the printers could reach the domain controller and the internet, so it is refused.

## Screens

| Screen | What it does |
|---|---|
| This morning | Tickets, faults in the order to fix them, the front of each switch, inventory errors and paths that must stay closed |
| A fault | How far the traffic gets, the lines that prove it, and a box to rehearse your own commands |
| Files | Edit the sample, or add your own switch logs, DHCP exports and lists |

## Why it is built this way

- **The app reads what an engineer already has.** It takes the output of `show running-config`, `show interfaces status`, `show cdp neighbors` and `show mac address-table`, and two PowerShell exports from the DHCP server.
- **One interpreter reads the configuration and runs the change.** A proposed line follows the same rules as a saved one: a VLAN list without `add` replaces the old list, and an access list stops at the first match.
- **A fix is judged by what else it does.** After a change the whole inventory is checked again. A device that stops, a lost switch, a closed path that opens or a doubled address means a refusal, on the server too.
- **A command the app does not know stops the rehearsal.** An unreadable entry in an access list that is in use stops the whole answer. Saved lines that often change the answer, such as port security or a second address, are listed on the first screen. Other unread saved lines are not reported.
- **The ticket text is shown, not interpreted.** The device on the ticket decides the fault. If its checks pass, the ticket is marked **Desk job**. If no check covers the device, the ticket says so.

![The shortcut refused, with the phones and printers it would cut off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/many-tickets-one-fault/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser holds files and changes] -->|sent with every request| A[FastAPI]
  A --> E[evidence.py reads the files]
  E --> I[ios.py switch configuration]
  E --> D[dhcp.py scopes and leases]
  A --> T[triage.py groups, suggests, rehearses]
  T -->|proposed lines| I
  T -->|proposed cmdlets| D
  T --> P[trace.py follows every device]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest, Vitest |

There is no database and no AI model.

## Run it

Needs Python 3.11 or newer and Node 22. The page is then at http://localhost:8080.

```bash
cd web && npm ci && npm run build && cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn faultdesk.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. The browser tab keeps the files and the applied changes, also over a reload, and sends them with each request.
- **Order:** faults are sorted by the number of devices they stop, then by tickets, then by the oldest ticket.
- **Switches:** Cisco IOS syntax with one routing switch. VLANs, trunks, port channels, gateways, DHCP relays, static routes and access lists are followed, including the answer on its way back.
- **DHCP:** `Set-DhcpServerv4Scope` and `Remove-DhcpServerv4Lease` can be rehearsed. Exclusions in a scope are not read.
- **Limits:** 2 MB per request, 3,000 rows per list and 500 characters per log line. Spanning tree, wireless, routing protocols and the rules inside the firewall are not modelled.
- **What it cannot know:** a rehearsal is as fresh as the logs. It does not see a fixed address missing from the inventory, or a cable pulled after a port was shut.
- **Tests:** the sample morning worked out by hand, IOS rules line by line, hidden faults, rollbacks, damaged files and parallel visitors.
- **Not included:** sign-in, a link to a ticket system, and typing commands on a device.
