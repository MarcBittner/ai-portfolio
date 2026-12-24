# Site network triage desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://site-network-triage-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A warehouse stops when its scanners or label printers lose the network. This app takes the
ticket, checks the path from the device to the system it needs, shows where it stops, and
writes the change that fixes it, with a rollback, for an engineer to approve.

**Live demo: [site-network-triage-desk-demo.tanglement.dev](https://site-network-triage-desk-demo.tanglement.dev)**

All sites, people and tickets are invented. Changes run against a model of the network, not real devices.

![A dock scanner ticket with the failed uplink check and the proposed switch change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/site-network-triage-desk/docs/screenshot.webp)

## Try it

1. The ticket **INC-2041** is open. The check **Uplink trunk** fails: VLAN 30 is missing. Press **Approve and apply**.
2. The path now stops at **Firewall**. Press **Approve and apply** again. The ticket turns **resolved** and the reply to the dock supervisor changes.
3. Press **REQ-318**. The new hire is missing from the remote-access group. Approve the change.
4. Under **Test a path** pick Memphis fulfillment center, Wi-Fi Guest and `wms.corp.example`, then press **Run test**. Guest Wi-Fi reaches the warehouse system, which it should not.
5. Under **Site standard** press **fail · see change** on the MEM row for SOP-1, approve it, and press **Run test** again. It is now blocked. **Reset the network** starts over.

## Screens

The app is one page.

| Part | What it does |
|---|---|
| Sites | Open tickets and standard findings for each warehouse and the remote office |
| Tickets | The report, the checks in order, the proposed change and rollback, and a reply and ticket note |
| Site standard | Guest isolation, management settings and firmware, per site |
| Test a path | Pick a site, a device and a destination and run the same checks |
| Change log | What was approved, in order |

## Why it is built this way

- **The cause comes from the configuration, not from the ticket.** Each check reads the modelled SSID, port, trunk, DHCP scope, name, firewall policy or VPN selector. The ticket only says which device and which destination. This holds for the faults the checks model, not for radio, cabling or hardware problems.
- **The path stops at the first failure.** A second fault shows up after the first is fixed, as in the dock scanner ticket.
- **A person approves each change.** The server accepts a change only if the current configuration calls for it. It does not check who is asking.
- **Changes are written for the gear at the site.** Meraki sites get Dashboard API requests, UniFi sites get controller steps, and firewall changes are FortiOS commands. They are written from a model and have not been run on devices.

No language model is used: the checks and the replies are plain code, so the same ticket gives the same answer.

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|approved changes| A[FastAPI]
  A --> R[Rebuild network from seed plus changes]
  R --> T[Path checks]
  R --> S[Site standard audit]
  T --> F[Proposed change and rollback]
  S --> F
  F --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Page | One HTML file with plain JavaScript |
| Tests | pytest with FastAPI's test client, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn netdesk.api:app --port 8080
```

## Technical details

- **State:** the server keeps none. The page sends the list of approved changes and the server rebuilds the network from the seed, so visitors do not affect each other. Reloading the page starts over.
- **Data:** `src/netdesk/sites.py` holds the sites, users and tickets, with the faults set in the configuration.
- **VPN access:** the VPN ticket checks the account, the access group, the second factor and name lookup. It does not model the VPN client or the firewall policy behind it.
- **Audit:** three rules. A real standard would have more.
- **Not included:** device APIs, sign-in, roles, ticket system links, alerting and history.
