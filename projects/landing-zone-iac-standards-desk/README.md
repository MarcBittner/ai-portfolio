# Landing zone and Terraform standards desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://landing-zone-iac-standards-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team gives other teams cloud accounts and shared Terraform code, and needs both
to stay consistent. This desk plans an account and network layout and checks Terraform
modules against the team's rules.

**Live demo: [landing-zone-iac-standards-desk-demo.tanglement.ai](https://landing-zone-iac-standards-desk-demo.tanglement.ai)**

The teams and their modules are invented, and nothing touches a real cloud.

![A planned account tree and network address table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/landing-zone-iac-standards-desk/docs/main.webp)

## Try it

1. On **Platform domains**, read the three domain cards. Kubernetes and cloud foundations each show 1 of 2 modules passing.
2. Open **Landing zone** and press **Plan landing zone**. You see the account tree, the address table, access roles, guardrails and Terraform.
3. Press **Try a too-small block**. It is refused: the base block must be between /8 and /16.
4. Set **Cloud** to Azure and press **Plan landing zone** to get management groups and subscriptions.
5. Open **IaC standards gate**. Press **Load module with problems** for twelve findings, then **Load compliant module** to see it pass.

## Screens

| Screen | What it does |
|---|---|
| Platform domains | Three domains with a service target, a risk, a next step and module scan results |
| Landing zone | Accounts or subscriptions, hub and spoke addresses, access, guardrails and Terraform |
| IaC standards gate | Lists each finding with its block's line, rule and fix, and a pass or block verdict; over 20000 characters is refused |

## Why it is built this way

- **One rule set checks three things.** Pasted code, the five sample team modules and the generated Terraform go through the same function. The limit: the web page does not run the remote state rule on pasted code.
- **An error blocks, a warning does not.** The gate reads "block" when at least one rule marked as an error fires. The limit: it is a verdict on screen and is not wired to a repository.
- **Addresses are computed, then checked for overlap.** Each region gets a hub and each environment a spoke inside the base block you give. The limit: nothing compares the plan with networks that already exist.
- **The check needs no Terraform program.** A small reader finds blocks written with quoted labels. The limit: it evaluates nothing, and can read code inside block comments as live.

![The standards gate listing findings in a sample module](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/landing-zone-iac-standards-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One web page] --> A[FastAPI app]
  A --> P[Landing zone planner]
  A --> S[Block reader and rules]
  P --> T[Code writer] --> S
  M[Sample modules] --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with plain browser script |
| Networks | Python standard library address arithmetic |
| Output | Generated infrastructure code as text |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn lzdesk.api:app --port 8080
```

## Technical details

- **Rules:** nine, `IAC001` to `IAC009`: variable and output descriptions, version pins, remote state, tags, literal secrets, pinned module sources, names and world-open inbound rules.
- **Rule reach:** they are pattern checks. A plain password in a variable default passes, and so does some world-open rule syntax. They do not replace Terraform's own validation or a policy engine.
- **Terraform:** the generated code calls network modules for hubs and spokes. It does not create the accounts, access roles or guardrails, and it does not connect the networks. It has not been run with Terraform.
- **Inputs:** up to three regions and four environments, with a lowercase product name.
- **Data:** no database. Module samples are written in the code.
