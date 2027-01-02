# Check a sign-in system change before release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sign-in-vault-change-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)
[![Bicep](https://img.shields.io/badge/Bicep-0078D4)](https://github.com/Azure/bicep)

An engineer must approve a change to a customer sign-in system tonight. This app reads the planned
setup and says whether strangers get into the key vault, or own services get locked out, with the
line that decides it.

**Live demo: [sign-in-vault-change-check-demo.tanglement.dev](https://sign-in-vault-change-check-demo.tanglement.dev)**

The company and its data are made up. No Azure account is connected.

![A first draft with two ways in for strangers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sign-in-vault-change-check/docs/screenshot.png)

## Try it

1. Leave **The change** on **First draft** and press **Check this change**. It reads: do not release, 2 ways in for strangers, 0 of 5 own services cut off.
2. Press the row **The release pipeline can give anyone access to the keys**. You see the Bicep line and the fix as a diff.
3. Choose **Closed in a hurry** and check again. Strangers are out, but the sign-in web app and the release pipeline are cut off.
4. Choose **Closed properly** and check. It can be released, and **The order of release** lists seven steps with the way back for each.

A fourth choice, **No change tonight: what is live?**, compares the code with a made-up answer from Azure. Putting the code back after a change by hand would cut off the report job. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Strangers | Looks for an open network door on the vault, and for identities that can hand out access |
| Our own services | For each of the five, checks for a network way in and the right permission |
| Opened row | Shows file and line, a fix where one is needed, and what the trade words mean |
| Count | Runs the checker over saved cases at every press and shows how many it got right |

## Why it is built this way

- **Two files are read together.** One team writes Terraform, another Bicep. Names and network links are matched by full Azure resource id, ignoring letter case.
- **A missing line is not a no.** The plan holds `null` for public access nobody wrote. The provider's default is open, so `null` is read as open.
- **Unknown never counts as fine.** What neither a file nor a default decides is shown as "cannot be told".
- **A service needs a way and a permission.** The way needs an endpoint, a DNS record, a DNS link and a network path.
- **The answers came first.** 60 variations were answered by hand before the checker existed. A separate AI assistant, which never saw the checker, then wrote 20 more. The first run got 19 right. The miss was an agent pool with no network of its own, now repaired. No dangerous case was let through.

![A row opened at the line that decides it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sign-in-vault-change-check/docs/detail.png)

For rules about one setting, start with Azure Policy or a scanner such as Checkov; this is for what hangs on several files.

## Who runs it this way

A public Terraform module for the vault uses the same parts: private endpoints with a private DNS zone group, firewall rules, and public access that is on unless set off. Opened 2027-01-02: <https://raw.githubusercontent.com/Azure/terraform-azurerm-avm-res-keyvault-vault/main/README.md>. The provider's default was read here: <https://raw.githubusercontent.com/hashicorp/terraform-provider-azurerm/v5.16.0/website/docs/r/key_vault.html.markdown>.

## Architecture

```mermaid
flowchart LR
  T[Terraform files] -->|terraform test, mocked| P[planned JSON]
  B[Bicep files] -->|bicep snapshot| P
  P --> C[Python checker]
  Y[pipeline file, services.json, live answer] --> C
  C --> A[FastAPI] --> W[one page]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Infrastructure code | Terraform 1.17.3 with azurerm 5.16.0, Bicep 0.50.24 |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11. From the repository root:

```bash
cd projects/sign-in-vault-change-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn vaultcheck.app:app --port 8080
```

Then open http://localhost:8080. To rebuild the planned files, run `sh scripts/make_plans.sh`.

## Technical details

- **Privacy:** the visitor types and uploads nothing; the server keeps no state.
- **Data:** all ids, names and the live answer are made up.
- **Tests:** traps, saved cases, API, and a hash tying each plan to its source files.
- **Limits:** one vault and five services; no network security groups, route tables, custom DNS servers or deny assignments.
- **Not checked:** the rights the pipeline needs to create resources or peer networks.
- **Never deployed:** no file here, including azure-pipelines.yml, has run against an Azure account.
- **Sources:** other Azure behaviour was checked through search results; the product's documentation pages could not be opened while building.
- **Assumptions:** another team owns the report job; the condition names the three roles this change hands out.
- **Left out:** a sign-in, a chat and a model, because rules decide this and can be tested.
- **Main choice:** read planned output from the real tools; parsing the source text was not taken.
- **At ten times the size:** plan in the pipeline at each change and load rules per resource type.
- **People's data and legal duties:** none is held, so no duty over personal data arises from this demo.
