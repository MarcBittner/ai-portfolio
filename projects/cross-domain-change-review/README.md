# Cross-domain change review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-domain-change-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://www.terraform.io/)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform that moves files from a restricted network to a more restricted one has to stay
separate, stay up and stay traceable. A small change to its infrastructure can undo that.
This app is the desk where a lead engineer reviews those changes: it checks the Terraform
plan, shows what a zone failure would do, and writes a review the author can learn from.

**Live demo: [cross-domain-change-review-demo.tanglement.dev](https://cross-domain-change-review-demo.tanglement.dev)**

All names, networks, images and merge requests are invented.

![A change that joins the two sides directly, stopped by the policy gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-domain-change-review/docs/main.webp)

## Try it

1. Open the page. The change **Direct sync so reporting gets data sooner** is selected, the policy gate reads "failed", and the findings name the peering connection and the security group rule.
2. Press **Trim the monthly bill**. Three rules fail, and **If one availability zone fails now** shows the database and the guard service in red.
3. Under **What this change sets**, set **Guard copies** to 2, **Database standby** to on and **Backup days** to 14. Press **Run pipeline**. All 8 rules pass and **Approve** turns on.
4. Press **Fix: guard cannot read the new bucket**. The **Review to the author** box holds a draft that says what failed, why and what to try. Edit it, then press **Send back**.
5. To check a plan of your own, paste `terraform show -json` output under **Check your own plan** and press **Check plan**.

## What it does

| Part | What it does |
|---|---|
| Changes waiting for review | Four merge requests from invented engineers, one of them clean |
| What this change sets | Six settings that map to Terraform variables |
| Pipeline and findings | The failed rules, the resources that failed them, the reason and a fix |
| Zone failure table | Which services and database ride out the loss of a zone |
| Review to the author | A draft built from the findings. **Approve** is off when the last run shown failed a rule |
| Check your own plan | The same rules on pasted plan JSON, up to 200 KB |

## Why it is built this way

- **The verdict is read from a real plan.** `scripts/make_plans.py` runs `terraform plan` for the 96 combinations of settings and the app serves the recorded result. The plans are made from an empty state without a cloud account, so they show what would be created and not drift.
- **One gate for the page and the pipeline.** `gate.py` answers the browser, the command line and the policy stage in the `Jenkinsfile`.
- **The sides meet at the guard.** A peering connection, a transit gateway VPC attachment or a separate inbound rule that lists an IPv4 range overlapping the low side fails the first rule when the plan creates or keeps it. The limit: rules inside a security group block, rules that name a group or prefix list, and other routes are not detected.
- **A finding teaches.** Each rule carries its reason and a next step, and the draft review is assembled from them. The text is written by hand, not by a model.

![A cost cutting change: the zone failure table and the drafted review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-domain-change-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Terraform: three networks and three services] -->|terraform plan| P[(recorded plan JSON)]
  P --> G[gate.py]
  B[Browser] --> A[FastAPI] --> G
  U[Pasted plan] --> A
  J[Jenkinsfile policy stage] --> G
  G --> F[Findings and zone table]
```

## Stack

| Layer | Choice |
|---|---|
| Infrastructure | Terraform: private networks, container services, queues, a database, a role, an alarm and autoscaling |
| Pipeline | A declarative `Jenkinsfile`: format, validate, plan, policy gate, then a review prompt, with apply only on the main branch |
| App | Python 3.11, FastAPI, one static page |
| Tests | pytest over the recorded plans, the command and the API |

## Run it

Needs Python 3.11 or newer. Recording the plans again also needs Docker.

```sh
cd projects/cross-domain-change-review
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python scripts/make_plans.py   # optional, records the plans again
uvicorn changereview.api:app --port 8080
```

To gate a plan from the command line: `python -m changereview.gate plan.json`. When it can read the plan, it exits 1 if a rule fails.

## Technical details

- **State:** none on the server. Decisions and edits live in the browser tab and are gone on reload.
- **Tests:** they cover the recorded plans, the four changes, the zone table, the command and the API.
- **Privacy:** a pasted plan is checked in memory and is not written to disk. Do not paste a real one into a public demo.
- **Data:** the `.internal.example` registry and image digests are made up, so the Terraform plans but would not deploy as it stands.
- **Limits:** the rules read resources in `resource_changes`. Values Terraform only knows after apply are read as missing, so a rule can fail on them. A plan that deletes a data store without replacing it is not caught. The zone table reads copy counts, the standby flag and backup days; it does not simulate a cloud.
- **Not included:** sign-in, a real Git or Jenkins connection, Ansible, Linux host checks, cost estimates, and applying a plan from the app.
