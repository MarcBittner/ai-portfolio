# What an ad serving platform costs, and which savings are real

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-infra-cost-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://www.terraform.io/)

Teams that run ads spend heavily on cloud and data services, and a promised saving often never shows up on the bill.
This board shows who spends what, tracks each saving until the sample meter confirms it,
and checks planned infrastructure against agreed standards.

**Live demo: [ad-infra-cost-board-demo.tanglement.dev](https://ad-infra-cost-board-demo.tanglement.dev)**

All services, spend and vendor records are invented.

![Cost per million ad decisions for each service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-infra-cost-board/docs/main.webp)

## Try it

The sample is shared by all visitors, so press **Reset sample data** first.

1. On **Cost visibility**, press **Assign tags** beside the first untagged resource. The tagged share rises from 81.9% to 89% and the unowned amount falls to $68,000.
2. Open **Savings tracker**. On "Move segment builds to job clusters", press **Agree with team**, **Start work**, then **Verify on the meter**. It becomes verified with a measured saving of $21,500.
3. Do the same on "Cut unused custom metrics". The meter shows $3,900 of $13,000, so it is not counted and goes back to in progress.
4. Open **Standards**. The hand-written plan fails 7 checks. Pick "Bid gateway, built from the shared module" and press **Check plan**: all 7 pass.
5. Set **Hourly commitment ($)** to 500 and press **Model commitment**. Coverage reaches 100%, and it costs $83,583 a month more than paying on demand.

## Screens

| Screen | What it does |
|---|---|
| Cost visibility | Spend by team and by service, cost per million ad decisions, and untagged resources |
| Savings tracker | Six findings, each worked from found toward verified against a target |
| Standards | Checks two saved Terraform plans and models a compute commitment |
| Vendor reviews | Commitment used, availability, incidents and roadmap asks for four vendors |
| Executive summary | Facts and recommendations built from the current numbers |

## Why it is built this way

- **A saving counts only when the meter confirms it.** It has to reach 75% of the estimate. The limit: the meter readings here are sample values written into the code, not a real bill.
- **The module and the checker read one standards file.** The Terraform module refuses an unapproved instance family and a small production group, and the checker tests a finished plan, which also catches hand-written changes. The limit: the checker looks only at launch templates and autoscaling groups, so a plan with neither passes with no checks. Capacity and zones are checked only where the environment tag reads exactly prod.
- **The recommended commitment stays inside the coverage band.** It is the largest saving with 70 to 85% of usage covered, since covering the peaks means paying for idle hours when traffic is low. The limit: it rests on one modelled month and one flat discount of 28%.
- **The numbers come from code, not a model.** Totals, stages and summary sentences are computed from the records, so a figure can be traced. The limit: the dollar records are invented and fixed, and the month names in the summary are written into the sentences.

![The hand-written plan failing its standards checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-infra-cost-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Cost and savings engine] --> D[Sample records in memory]
  A --> C[Plan checker]
  P[Saved Terraform plans] --> C
  S[standards.json] --> C
  S --> M[Terraform module]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with its own script |
| Infrastructure | Terraform module with preconditions, AWS provider |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder, then open http://localhost:8080.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn adcost.api:app --port 8080
```

## Technical details

- **Plans:** the two plan files in `src/adcost/plans` are saved in the shape of `terraform show -json`, one for the module example and one for the hand-written example. The app does not run Terraform and takes no uploaded plan.
- **Commitment model:** 720 hourly values with a daily curve and busier weekends. A commitment is charged for each hour, used or not.
- **State:** held in memory and shared by all visitors. **Reset sample data** or a restart puts it back.
- **Privacy:** there is no sign-in and the page asks for no personal data.
- **Tests:** they cover matching totals by team, service and vendor, the tagging and savings rules, both plans and the commitment arithmetic.
- **Not included:** live billing or vendor connections, and applying changes to a cloud account.
