# Azure Private Path Troubleshooter

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://azure-private-path.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

One system in a private cloud network can no longer reach another, and somebody has to find out why.
This app shows which step of the connection is blocked, tests a fix before it is applied, refuses the
fix if it weakens security, and writes the request for the people who approve changes.

**Live demo: [azure-private-path.demo.tanglement.ai](https://azure-private-path.demo.tanglement.ai)**

The network, the tickets and the addresses are invented. The app does not connect to Azure.

![A ticket with its connection blocked at the first step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-private-path-troubleshooter/docs/main.webp)

## Try it

1. The page opens on `INC-4182`. The path trace has one red box, **DNS**: the name of the key store resolves to a public address, and public access is off.
2. Press **Enable public access on the vault**. The connection would now work, but the page says "Gate refused" and marks three checks as failed.
3. Press **Link the private DNS zone to the data VNet**. The page says "Gate passed" and shows the Terraform to add.
4. Press **Write change request**. You get the cause, the change, the checks, how to verify it and how to roll it back.
5. Pick `INC-4190`, `INC-4203` or `INC-4217` on the left. They are blocked at **Source NSG**, **Destination NSG** and **Route**.

## What it does

| Part | What it does |
|---|---|
| Path trace | Follows one connection step by step and shows the rule or setting behind each step |
| Choose a fix to test | Two prepared fixes per ticket: a narrow one and a quick one |
| Path after the change | Runs the trace again with the fix in place, then lists eight checks |
| Write change request | A text for the change board, offered when the checks have passed |

## Why it is built this way

- **A fix is tested on a copy of the network.** The app builds the network fresh, applies the change and traces the connection again. Limit: there are two prepared fixes for each ticket, and the page has no field for a fix of your own.
- **A fix that works can still be refused.** Four connections that must stay closed are traced too, such as the internet to the key store. In three of the four tickets the quick fix connects and is refused anyway. Limit: the gate knows a short list of dangers. A rule that names the whole internet as `0.0.0.0/0` instead of a star gets past it.
- **The trace stops at the first block.** The order is name lookup, outbound rule, route, inbound rule. Limit: a second fault further along stays hidden until the first is fixed.
- **The same check runs as a command.** It exits 1 when a fix is refused, so a pipeline can stop there. Limit: it takes a ticket and the name of a prepared fix. It does not read a Terraform plan.

![A fix that would work, refused because it opens the vault to the internet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-private-path-troubleshooter/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] --> A[FastAPI app]
  A --> C[changes.py: tickets, fixes, gate, change request]
  G[gate.py: command for a pipeline] --> C
  C --> E[engine.py: step by step trace]
  C --> S[estate.py: invented network]
  T[terraform: base network] -.->|names used by the fixes| C
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, served by Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Network code | Terraform with the azurerm provider, version 4 |
| Pipeline | A sample GitLab file that runs the gate and validates the Terraform |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/azure-private-path-troubleshooter
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn privpath.api:app --port 8080
```

## Technical details

- **What the trace knows:** links of private DNS zones, name forwarding from the datacenter, the peering between networks, security rules by priority with the built-in default rules last, and public access to a service.
- **The gate as a command:** `python -m privpath.gate INC-4182 quick` prints the eight checks and exits 1.
- **Control numbers:** the checks carry the numbers SC-7, AC-4 and CM-3 from a public security catalogue. They are labels on a few checks, not a compliance assessment.
- **Terraform:** `terraform/main.tf` holds the resources the fixes attach to. A test confirms that the narrow fixes name resources declared there.
- **Privacy:** there is no sign-in, and the app saves nothing a visitor does.
- **Tests:** the blocked step of each ticket, both fixes of each ticket, rule priority, the default rules, the command's exit code, and the API.
- **Not included:** a real subscription, route tables, firewalls, application security groups, and your own network as input. No language model is called.
