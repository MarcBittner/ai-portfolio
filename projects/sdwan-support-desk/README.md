# SD-WAN support desk for managed sites

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sdwan-support-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Hosted model](https://img.shields.io/badge/model-optional_hosted_LLM-6b7280)

A network engineer at a provider that looks after other companies' sites gets tickets such as
"calls are choppy" or "the branch is down". This app shows the readings, lets the engineer test a
router or firewall change on a copy of the site, and then writes the updates for the customer and
the carrier. It also checks a new site's order and writes its starting configuration.

**Live demo: [sdwan-support-desk-demo.tanglement.dev](https://sdwan-support-desk-demo.tanglement.dev)**

All customers, carriers, circuit numbers and addresses are invented.

![A choppy-calls ticket with path readings and a change tested on a copy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sdwan-support-desk/docs/ticket.webp)

## Try it

1. Open **Calls are choppy since this morning**. The **SD-WAN path readings** show loss and jitter on the fiber circuit while voice still uses it.
2. Pick **Pin voice to the cable circuit only** and press **Test on a copy**. Call quality passes, but the check that voice survives the loss of either circuit fails.
3. Pick **Tighten the voice SLA so calls move to the healthy circuit** and press **Test on a copy**. All checks pass.
4. Press **Approve change and draft updates**. You get a **Customer update** and a **Carrier escalation** with the circuit number and the measured loss. Tick **Let a model word the customer update** first to have a model reword it.
5. Press **Turn up a new site**, then **Check and build configuration**. The order is refused: two subnets overlap and voice reserves more than the upload speed. Change **Guest subnet** to `10.30.30.0/24` and **Reserved for voice (Mbps)** to `10`, and press it again to get the configuration.

## Screens

| Screen | What it does |
|---|---|
| Tickets | Five faults by priority: SD-WAN steering, BGP, NAT on a new VLAN, SIP on a firewall, VRRP failover |
| Ticket detail | Readings, three proposed changes with their configuration, and before and after checks |
| Close it out | The customer update and the carrier escalation |
| Turn up a new site | Order checks, then FortiGate interfaces, BGP, a voice shaper and policies |

## Why it is built this way

- **The change is tested before it is offered for approval.** The app applies it to a copy of the site and reruns the checks; this covers only what the site model contains.
- **A shortcut has to pass the other checks too.** Pinning voice to one circuit or opening the firewall can clear the symptom while failing redundancy or guest isolation.
- **Code decides, the model only rewords.** Model text that adds a number or one of a listed set of promises is dropped for the fixed wording; other false statements would get through, so a person reads it.
- **It works with no model.** The fixed wording comes from the ticket facts, and the page says who wrote the text.

![A new site order refused for overlapping subnets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sdwan-support-desk/docs/turnup.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> T[Sample tickets and site state]
  T --> C[Checks: SLA, MOS, BGP, NAT, SIP, VRRP]
  A --> U[Turn-up order checks and FortiOS text]
  A --> N[Customer and carrier drafts]
  N -->|optional rewording| M[Hosted model gateway]
  M --> V[Number and promise check] --> N
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Page | One HTML file with plain JavaScript |
| AI | Optional hosted model behind `LLM_GATEWAY_URL` |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
pip install -e ".[dev]"
pytest
uvicorn sdwandesk.api:app --port 8080
```

## Technical details

- **Site model:** two circuits, a voice SLA and steering order, one BGP neighbor, firewall policies, the SIP ALG and a VRRP pair. It is a teaching model, not a device emulator, and it connects to no equipment.
- **Call quality:** a simplified form of the ITU-T G.107 E-model turns latency, jitter and loss into an estimated MOS. Treat it as a rough guide.
- **Configuration text:** written in FortiOS style and not run against a device. SD-WAN steering on other vendors' platforms is set differently.
- **Data:** nothing is stored. Approvals live in your browser tab and are gone when you reload.
- **Not included:** OSPF, full QoS class design, and audit records.
