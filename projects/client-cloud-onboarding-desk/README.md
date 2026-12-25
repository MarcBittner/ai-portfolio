# Client cloud onboarding desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-cloud-onboarding-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

An investment firm wants to move its email, files and servers to Microsoft 365, Azure and AWS.
The engineer doing the move needs to find what would break it first. This app reads a list of
the firm's systems, says GO or NO-GO, and prepares files for the work.

**Live demo: [client-cloud-onboarding-desk-demo.tanglement.dev](https://client-cloud-onboarding-desk-demo.tanglement.dev)**

The firm, its staff and the figures are invented.

![A NO-GO verdict with the cutover waves and the list of findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-cloud-onboarding-desk/docs/main.webp)

## Try it

1. Open the page. It loads Alder Point Capital and reads "NO-GO: 13 blockers before cutover".
2. In **Findings**, on the row about the Azure network and the office, press **Mark fixed**. The count drops to 12.
3. Press **Show Terraform network**. The Azure network now uses 10.50.0.0/16.
4. Press **Show PowerShell fixes**. The commands end in `-WhatIf`, a switch that previews a change without making it.
5. Press **Draft client status note**. The note appears with a line naming who wrote it.

## What it does

| Part | What it does |
|---|---|
| Assess environment | Runs the checks and shows GO or NO-GO, with five cutover waves |
| Findings | Each problem, why it matters, what to do, and whether it blocks the move |
| Server recommendations | A suggested target for each server, or "Needs review" for an unknown role |
| Take away | PowerShell fixes, a Terraform network file, an environment record and the status note |
| Discovery export | The inventory itself, which you can edit and assess again |

## How the AI is kept honest

- **Fixed rules decide GO or NO-GO.** A model writes only the status note. The limit: the rules read the fields in the inventory, and nothing is collected from a real system.
- **A wave behind a blocked wave shows Waiting.** If it has blockers of its own it shows Blocked. The order is Identity, Network, Servers, Mail, Files. The limit: the order is fixed and no dates are planned.
- **Account and share names are quoted as text in the PowerShell commands.** Each generated command ends in `-WhatIf`. The limit: the commands are not run or tested against a real system, and an engineer removes the switch by hand.
- **Code checks the model's note and swaps in a template when the check fails.** The screen says why. The limit: the check is rough, so some wrong numbers and wrong sentences pass.

![A status note drafted for the client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-cloud-onboarding-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page with the inventory] --> A[FastAPI app]
  A --> R[rules.py]
  A --> P[plan.py]
  A --> N[ai.py]
  N -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web | FastAPI and Uvicorn, with one static HTML page and inline script |
| Model | Optional gateway set by `LLM_GATEWAY_URL`; the code names no model |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. From the repository root:

```bash
cd projects/client-cloud-onboarding-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m onboarding   # then open http://localhost:8080
```

For a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` with no key or model name. Without it the template writes the note.

## Technical details

- **Blockers:** sign-in names ending in `.local`, `.lan`, `.internal` or `.corp`, missing multi-factor sign-in, mailboxes over 100 GB, duplicate addresses, an office network that overlaps the Azure or AWS one, an old VPN setting, servers listed as exactly Windows Server 2008 R2, 2012 or 2012 R2, no retention policy, an SPF record without the text `include:spf.protection.outlook.com`, shares open to Everyone, and paths over 400 characters.
- **Notes, not blockers:** accounts unused for over 90 days, and administrator accounts with a mailbox size above zero.
- **Input:** the user, server and share lists each hold up to 500 rows. The app also limits the whole inventory to 200,000 characters, counting an accented letter as several. A missing field that the checks read is refused.
- **Privacy:** the inventory is held in the browser and sent with each request, and the app does not store it. With a model, it sends the decision, the blocker count, the first three blocker titles, which can include names, and the network address the request came from.
- **API:** FastAPI lists the endpoints at `/docs`.
- **Not included:** collecting the inventory, running commands or applying the Terraform. **Mark fixed** works on the page's copy of the inventory only.
