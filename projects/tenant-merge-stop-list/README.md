# What stops when Azure accounts are merged

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-merge-stop-list-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has five Azure tenants (its own lists of who may sign in) and wants one. A move removes rights,
also for programs that nobody is moving. This page lists what stops on the
first Saturday, who notices, and the repair.

**Live demo: [tenant-merge-stop-list-demo.tanglement.dev](https://tenant-merge-stop-list-demo.tanglement.dev)**

The company, accounts, servers, people and figures are made up. Nothing is connected to Azure. It uses no AI.

![What stops when the first account moves, with an unlisted server on top](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-merge-stop-list/docs/screenshot.png)

## Try it

1. Read the list for **Staff tools**, the cheapest account: 7 things stop on January 23, 4 of them in accounts that are not moving.
2. The framed line is a job on FIN-PRINT-02, a server in no list. It would go unnoticed until February 1. Open **The repair** and press a file line.
3. Choose **Reports** and press **Show what stops**. The Saturday is refused: its files are locked with a key that moves with them.
4. Choose **Payments** and press **Show what stops**: 9 things stop, compared with 7 for Staff tools.
5. Press **Reset sample data**, then **Approve this Saturday**. Change the menu and the approval is gone.

## What it does

| Part | What it does |
|---|---|
| Menu | Picks the account that moves first. Code tries all 24 orders of the other four |
| The list | What stops, worst first, with owner, time, repair and check |
| Plan | Four steps for the night. After 10 PM there is no way back |
| The change, as files | Terraform, SQL for database rights, one Ansible play and one GitHub Actions workflow |
| Fold-outs | Services and monthly cost, other things removed, unknown kinds, and what was ignored and why |

## Why it is built this way

- **Both directions count.** A program loses access when the thing it opens moves, even if it stays. If the target moves before the program's account, the program is repaired twice. The order search minimises that, then stops on the second Saturday.
- **Only ids count.** Ids match in any letter case. Two programs with one name stay apart. Rights through nested groups, resource groups and subscriptions are followed.
- **A server can hide.** A sign-in from an address that no service uses is matched with the network log. The page calls the match an inference, not a proof.
- **Approval is exact.** It holds a fingerprint of choice, list and files. An old list gets HTTP 409 and the new one.
- **Faults are counted apart.** 30 generated companies write their answer before their exports. The finder misses 2 of 546 stops and names 0 for no reason. Both misses are quarterly jobs, which the 30 day log cannot show.

![A refused Saturday](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-merge-stop-list/docs/detail.png)

## Who runs it this way

Microsoft documents this move: [Transfer an Azure subscription to a different Microsoft Entra directory](https://learn.microsoft.com/en-us/azure/role-based-access-control/transfer-subscription).
It lists what is removed. The page could not be opened from the build machine, so it was read through web search
on January 2, 2027.

App registrations are our reading. A registration lives in a directory, not in a subscription, so it does not
travel. So each program needs an entry in Main (a service principal) or a new registration, and a new role. See
[apps and service principals](https://learn.microsoft.com/en-us/entra/identity-platform/app-objects-and-service-principals).

## Architecture

```mermaid
flowchart LR
  X[Made-up exports] --> F[finder.py]
  F --> O[order.py]
  F --> G[files.py]
  O --> V[views.py]
  G --> V
  V --> A[FastAPI]
  A --> P[HTML and JavaScript page]
  T[testfirms.py] --> C[count.py] --> V
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI, Uvicorn |
| Finder | Python standard library |
| Page | Plain HTML, CSS and JavaScript |
| File checks, build time only | Terraform 1.17.3, azurerm 5.16.0, azuread 3.10.0, ansible-core 2.19.15 |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/tenant-merge-stop-list
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m tenantstops
```

Then open http://localhost:8080. `data/check_files.py` repeats the file checks.

## Technical details

- **Privacy:** no sign-in, no uploads, no stored visitor data.
- **Data:** exports shaped like Resource Graph rows, role lists, sign-in and flow log rows and GitHub repositories, plus database grants and costs.
- **Tests:** the page company's stop list was written by hand before the finder. 
- **Checked files:** Terraform format check, validate and a simulated provider. Never run against Azure. The Ansible play passed a syntax check only. The workflow was only read as YAML.
- **Limits:** programs are matched to services by outgoing address. 
- **Assumptions:** staff accounts already exist in Main. A lock change takes until the next Saturday.
- **Left out:** moving mail and staff accounts, GitHub organisations, savings and price comparisons, a link chart, a readiness score, uploads, real sign-in, Azure connections.
- **Main choice:** evidence from rights and logs. A list kept by hand was not used, because it missed the server.
- **At ten times the size:** the 24 order search becomes 362,880 for nine other accounts. It would need a smarter search.
- **Where data is held:** only in memory. Real exports hold names and addresses, so data protection law would apply to them.
