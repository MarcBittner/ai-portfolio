# Imaging Release Guard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://imaging-release-guard-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A medical imaging service takes a scan order, books the patient, receives the scan and sends back
the report. A bad software release can leave a patient waiting. This demo can send a new version to
a few orders first, rolls it back when a check fails, and holds back a service whose cloud settings
were changed by hand.

**Live demo: [imaging-release-guard-demo.tanglement.dev](https://imaging-release-guard-demo.tanglement.dev)**

All data is invented. No cloud account is touched.

![A release rolled back because orders stopped moving](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/imaging-release-guard/docs/main.webp)

## Try it

1. Leave the preselected **Service**, **Version behaviour** and **Rollout** as they are and press **Run release**. It rolls back at the 25% step because orders are stuck. The summary counts 15 orders on the faulty version; the table also shows 3 sent at 5%, before the fault showed.
2. Set **Rollout** to **Blue-green: all at once** and press **Run release**. The same fault now reaches 60 orders.
3. Set **Service** to Report delivery 3.8.0 and **Version behaviour** to **Healthy version**, then press **Run release**. It is refused, because a public access block on report storage was switched off by hand.
4. Under **Terraform drift**, press **Revert to Terraform** under **Public access block switched off on report storage**. The Report delivery card turns to "Ready to release".
5. Press **Run release** again. The new version is promoted.

## What it does

| Part | What it does |
|---|---|
| Ready to release | A card for each of four services, showing the version and whether drift blocks it |
| Release a new version | Canary or blue-green rollout, with a table of the checks at each step |
| Terraform drift | Lists hand edits, why each matters and the command that would put it back |
| Compliance check | Six rules, run on the reviewed Terraform plan and on the simulated running state |

## Why it is built this way

- **A release is judged on stuck orders as well as errors and latency.** A version can answer requests and still leave orders sitting. A step fails if any of the three is over its limit. The traffic figures are scripted: the fault you pick decides them.
- **A canary sends fewer orders to a bad version before rolling it back.** Canary moves through 5, 25, 50 and 100% of traffic. With stuck orders it sends 18 orders to the new version, where blue-green sends 60. A latency fault is scripted to show at 50%, so canary sends 48.
- **A hand edit blocks the release of the service it touches.** The app compares each resource in the plan with the running state. A resource added by hand, outside the plan, is not detected.
- **Drift blocks a release; the compliance rules on their own do not.** The page shows both results. The command line version exits with an error when the first file fails a rule, or when a second file changes or deletes one of its resources. The report storage encryption rule checks that a setting exists, not which key it uses.

![Hand edits found by comparing the plan with the running state](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/imaging-release-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  P[plan.json from Terraform code] --> D[Drift compare and rules]
  H[Invented hand edits] --> D
  D --> A
  A --> R[Release simulation]
  P --> C[Command line check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with inline script |
| Infrastructure code | Terraform, AWS provider: a `service` module for the four services, `database` and `phi_bucket` modules |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m releaseguard.cli src/releaseguard/plan.json
uvicorn releaseguard.api:app --port 8080
```

Then open port 8080 on your machine in a browser.

## Technical details

- **Simulated:** the running state is the saved plan with three invented edits applied. Traffic, orders and check values are computed from fixed numbers. **Revert to Terraform** does not run Terraform.
- **State:** the page remembers which edits you reverted and sends that list when you run a release or revert an edit. Reload the page and the edits come back.
- **Limits of the rules:** the open port rule looks for `0.0.0.0/0`, so an opening to all IPv6 addresses passes it.
- **Command line:** `python -m releaseguard.cli plan.json live.json` takes a plan and, optionally, a second one to compare with.
- **Data:** service names, versions and orders are invented.
- **Tests:** the public access, encryption, backup and private database rules, drift detection, the release block, rollback for each fault in both rollout styles, and command line exit codes.
- **Not included:** AWS access, a real load balancer and a login.
