# vSphere to Azure migration planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vsphere-azure-migration-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)
![PowerShell](https://img.shields.io/badge/PowerShell-5391FE?logo=powershell&logoColor=white)

An infrastructure team has to move part of a VMware estate to Azure without breaking what
stays behind. This app reads a server inventory, decides what moves and what stays, orders
the moves into waves, and writes the Terraform and PowerShell to start from.

**Live demo: [vsphere-azure-migration-planner-demo.tanglement.dev](https://vsphere-azure-migration-planner-demo.tanglement.dev)**

All servers, addresses and notes are invented.

![The waves screen, with the reasons a wave is held and a written change summary](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vsphere-azure-migration-planner/docs/waves.webp)

## Try it

1. The sample plan loads by itself. On **Machines**, each server shows where it goes, its Azure size and why.
2. Find `badge-01` and press **Read this note**. A model says whether the note ties the server to the building, and quotes it. Press **Keep on vSphere**, and the plan is rebuilt. If no model answers, you decide with the same button.
3. Open **Waves**. On the **Pilot** card press **PowerShell** to read the script for that wave, then **Download**.
4. On **Wave 2**, press **Write the change summary**. The text says who wrote it: a model, or the plain rules.
5. Set **Azure address space** to `10.20.0.0/16` and press **Plan the migration**. It overlaps a data center VLAN, so **Terraform** shows a warning and no code.

## Screens

| Screen | What it does |
|---|---|
| Machines | Target, Azure VM size, reasons and warnings for each server |
| Waves | Who moves together, what holds a wave, which connections cross the link afterwards |
| Network | ExpressRoute or VPN sizing, the ESXi hosts still needed, subnets and VLANs |
| Terraform | The landing network as one file to download |

The **Inventory** box at the top takes your own CSV in the same columns. **Reset sample data** restores the sample.

## How the AI is kept honest

- **Rules make the plan.** Targets, sizes, waves and code come from Python. The model reads an owner's note and writes a summary. Its suggestion changes the plan only when you press the button.
- **A note verdict needs a quote.** The answer is thrown away unless the quoted words appear in the note. The quote does not prove that the verdict is right.
- **A summary is checked for new figures and names.** A number in digits, or a listed server, that is absent from the facts gets the text thrown away. Numbers written as words and wrong wording get through.

![A model reading an owner's note about door readers and suggesting the server stays](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vsphere-azure-migration-planner/docs/plan.webp)

## Architecture

```mermaid
flowchart LR
  csv[Inventory CSV] --> parse[model.py]
  parse --> assess[assess.py: target and size]
  assess --> waves[waves.py: groups and holds]
  assess --> net[network.py: subnets and link]
  waves --> ps[runbook.py: PowerShell]
  net --> tf[iac.py: Terraform]
  note[Owner note] --> llm[llm.py] --> gw[Model gateway]
  waves --> llm
```

## Stack

| Part | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | Plain HTML, CSS and JavaScript |
| Infrastructure code | Terraform with the azurerm provider |
| Runbook | PowerShell with Az.Migrate, Az.Compute and VMware PowerCLI commands |
| Model | An OpenAI-compatible gateway, optional |

## Run it

You need Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn vazmig.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- **Sizing.** Busy-hour CPU and memory are fitted to a short list of B, D and E series sizes with headroom. Monthly figures are assumed rates in the code, not a quote.
- **Waves.** Servers that talk over SMB, SQL, Oracle, PostgreSQL or the line data port move together. A wave is marked held for an old restore test, an operating system past support, or a chatty partner left behind. The script refuses cutover until those are approved.
- **Script limits.** The PowerShell has been parsed, not run against a live vCenter or subscription. It expects replication to be set up in Azure Migrate first. File shares are copied separately.
- **Terraform limits.** The file passes `terraform validate`. It has not been applied. It does not create the ExpressRoute circuit, the on-premises side of the VPN, a firewall or a SQL service.
- **Privacy.** The app keeps no database. What you paste is used for the reply. A note or wave facts go to the model gateway when you press those buttons.
- **Limits.** Up to 200 servers per inventory. Restore test dates and dependencies are taken from the file as given.
