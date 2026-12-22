# client-cloud-onboarding-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://client-cloud-onboarding-desk-demo.tanglement.dev

![client readiness screen with blockers by wave](docs/screenshot.png)

An investment firm wants to move its email, files and servers to Microsoft 365, Azure and AWS. The engineer doing the move has to find what would break it before the weekend it happens. This demo reads an inventory of the firm's systems, says GO or NO-GO, lists what to fix and prepares the files for the work. The firm, its staff and all figures are invented.

## Try it

1. Open the page. It loads **Alder Point Capital** and reads **NO-GO: 13 blockers before cutover**, with five waves marked Blocked.
2. In **Findings**, on the row **The Azure network and the office both use 10.0.0.0/16**, press **Mark fixed**. The count drops to 12.
3. Press **Show Terraform network**. The Azure network now uses 10.50.0.0/16.
4. Press **Show PowerShell fixes**. Every command ends in `-WhatIf`, so it reports and changes nothing.
5. Press **Draft client status note** for a short NO-GO note to the firm, with a line saying who wrote it and what was checked.

## Why it is built this way

- Fixed rules decide GO or NO-GO, not a language model, so the same inventory always gives the same answer and each blocker can be traced to a field.
- A wave behind a blocked wave shows Waiting, because mail cannot move before sign-in and network work.
- A model writes only the status note. Code checks the decision and every number; a note that fails, or no model, gives a standard template and the screen says so.
- Commands are previews. An engineer reads them and removes `-WhatIf` by hand.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), one HTML page with plain JavaScript.
- Generates PowerShell (Active Directory, Exchange Online, SMB shares), Terraform (Azure virtual network, AWS VPC) and a Markdown record of the client environment.
- No database. The inventory lives in the browser and is sent with each request; editing it on the page changes the result.
- Tests (pytest) cover each planted problem, fixing all of them to reach GO, wave order, quoting of names placed in scripts, bad input and the note check.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: collecting the inventory from a real tenant, running any command, or applying the Terraform. **Mark fixed** only updates the inventory.

```sh
docker build -t client-cloud-onboarding-desk . && docker run -p 8080:8080 client-cloud-onboarding-desk
```
