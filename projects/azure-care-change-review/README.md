# Azure Care Platform Change Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://azure-care-change-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A care team opens members' care plans and medical records on a cloud platform. A small change
to that platform can expose the data, or lock the team out when a region fails. This app reads
a proposed change before it ships and says whether it is safe, and what it costs.

**Live demo: [azure-care-change-review-demo.tanglement.dev](https://azure-care-change-review-demo.tanglement.dev)**

The platform, the changes and the prices are invented.

![A change blocked because opening a care plan would take 120 minutes after a region is lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-care-change-review/docs/main.webp)

## Try it

1. The page opens on the change **Save money: run the care API in one region**. It is blocked: one recovery target is missed. Under **If East US 2 is lost**, opening a care plan takes 120 minutes against a target of 90.
2. In **Proposed change** pick **Let a reporting vendor query the database**. The first safeguard fails and names the database server and the firewall rule.
3. Pick **Add capacity for open enrollment**. It is ready for a second engineer, and the total under **Monthly cost** goes from $3,642 to $4,138.
4. Pick **Main branch today (no change)** and open **Edit the Terraform**. Choose `data.tf` in **File**, change `"Automatic"` to `"Manual"` and press **Review change**. A recovery target is now missed. **Undo my edits** puts it back.
5. Press **Download change record**. One file holds the safeguards, the outage result, the cost, the runbook and the diff.

## What it does

| Part | What it does |
|---|---|
| Proposed change | Five sample changes and the main branch, each open to your own edits |
| If East US 2 is lost | Minutes until care can go on, and minutes of data lost, against a target |
| Safeguards | Eight checks, each with the HIPAA or SOC 2 rule it supports |
| Monthly cost | Today against the proposal, line by line |
| Terraform diff | What the change adds and removes |
| Failover runbook for this version | The steps to follow if the region is lost |

## Why it is built this way

- **The review reads the Terraform, not the ticket.** Your edits are parsed and checked the same way as the sample changes. Limit: the checks know the resource types this platform uses. A new kind of database that is open to the internet passes unseen.
- **Safe and available are two separate gates.** The one-region change passes all eight safeguards and is still blocked, because the outage drill fails. Limit: the drill loses one region on paper. Its minutes are planning assumptions, not measurements.
- **Terraform that does not parse is not approved.** A broken file gets an error with its name, and a `public_network_access_enabled` that depends on a variable counts as open. Limit: `allow_nested_items_to_be_public` set by a variable passes, and modules are skipped without a warning.
- **The runbook follows the code.** Remove the second region from the app and the runbook tells you to build it during the outage. Limit: the first and last steps are fixed text.

![The monthly cost, the Terraform difference and the failover steps for the proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-care-change-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|change and edited files| A[FastAPI]
  T[Terraform files of the platform] --> P[Parser]
  A --> P
  P --> S[Eight safeguard checks]
  P --> D[Region outage drill]
  P --> C[Cost estimate]
  S --> R[Verdict and change record]
  D --> R
  C --> R
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file, no framework |
| API | Python 3.11, FastAPI, Pydantic |
| Parser | `python-hcl2` |
| Reviewed code | Terraform for Azure: App Service, SQL, storage, Front Door, Key Vault, Log Analytics |
| Tests | pytest |

## Run it

Needs Python 3.11. No database and no cloud account.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn carereview.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Privacy:** nothing you type is saved. Each review is worked out from the request and returned.
- **Limits on edits:** a file may hold up to 12,000 characters, and only the six files of the platform are accepted.
- **Regions:** `for_each` works with a local map of regions. A variable there is refused with a message.
- **Safeguard rules:** they point a reviewer to the rule a check supports. They are not proof of compliance.
- **Cost:** a fixed price table in `cost.py`, with an assumed amount of records and logs. It compares two versions and is not a quote.
- **Tests:** the expected verdict of each sample change, one broken safeguard at a time, a hand edit and the API errors.
- **Not included:** the platform is not deployed, and no Terraform plan is run. There is no sign-in and no link to a code host.
