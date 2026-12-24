# AWS Environment Promotion Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-env-promotion-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A team runs the service veterans use to check the status of a claim. One careless change to
its infrastructure can expose their records or delete the database. This app reads the
proposed change, says what is wrong and how to fix it, and walks a clean one from test to production.

**Live demo: [aws-env-promotion-gate.demo.tanglement.ai](https://aws-env-promotion-gate.demo.tanglement.ai)**

The service and its data are invented, and nothing touches a real cloud account.

![A change blocked from dev, staging and production, with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-env-promotion-gate/docs/main.webp)

## Try it

1. Under **Change to review**, choose **Open the database so a developer can debug**. It says "Blocked. Nothing can be deployed." and lists two findings, each with a fix button.
2. Press the button to **Limit the rule to the private network**, then the one to **Remove the public address**. The verdict changes to "Checks passed. Ready for dev."
3. Tick **Fail the health check** and press **Deploy to dev**. Dev shows "Rolled back", and the log says the previous release was restored.
4. Clear the tick. Press **Deploy to dev**, then the staging button, then **Promote to prod**. The verdict reads "Released to production."
5. Now choose **Tidy up: rename the database**. It breaks no security rule, but it would replace the database and start empty, so it is blocked.

## What it does

| Part | What it does |
|---|---|
| Proposed change | Four sample changes in Terraform text, which you can edit and check again |
| Release pipeline | Shows dev, staging and prod, with the deploy button for each and a log |
| Findings | Says what is wrong, why it matters, which security control it touches, and offers a fix |
| Terraform plan against what is live | Lists what would be created, changed, replaced or destroyed |

## Why it is built this way

- **A change is checked once per environment.** A database in one zone is fine in dev and caught in prod. A problem in one environment blocks the change from the first deploy on.
- **Losing data blocks a change by itself.** Renaming or removing a database or a bucket breaks no security rule, so the plan step looks for it. It knows three settings that force a replacement: a database's identifier, its engine and a bucket's name. Another one, such as the database's user name, passes.
- **The server runs the checks again on each deploy.** An edited page cannot push a change that fails them. The order is weaker: the page tells the server which environments are done, and the server believes it.
- **A fix is a plain edit you can read.** It changes the Terraform text and goes through the same checks. The rules read security groups, not separate rule resources, so an open port written that way is missed.

![A change that opens the database, blocked in all three environments, with the findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-env-promotion-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|Terraform text| A[FastAPI app]
  C[Command line] --> G
  A --> G[Gate: once per environment]
  G --> T[Parse Terraform]
  T --> R[Security rules]
  T --> P[Plan against the live file]
  R --> V[Verdict]
  P --> V
  V -->|clean| D[Simulated deploy and health check]
  D -->|fails| X[Simulated rollback]
  V -->|blocked| F[Findings and fixes] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Terraform reader | `python-hcl2` |
| Page | One plain HTML file, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. The second to last command checks a file from the command line and ends with exit code 1 when the change is blocked.

```bash
cd projects/aws-env-promotion-gate
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m envgate src/envgate/data/main.tf
uvicorn envgate.app:app --port 8080   # http://localhost:8080
```

## Technical details

- **Rules:** they cover security groups, databases, storage buckets, access policies, Kubernetes clusters and load balancer listeners. Each finding names a NIST 800-53 control. Passing them is not a security review.
- **Plan:** it compares your text with a built-in live file. It is not `terraform plan`. It reads simple variable references, and no modules, state or provider defaults.
- **Simulated parts:** deploys, health checks, rollback and the monthly prices. The page says what would happen, and no command runs.
- **Privacy:** the server stores nothing. The text you check is read, answered and dropped.
- **Pipeline example:** `deploy/github-actions.yml` shows how a build could run the same command line check.
- **Tests:** they cover the rules, the fixes, the plan, the order of environments, a failed health check, unreadable Terraform and the command line.
- **Not included:** sign-in, a record of approvals, CloudFormation and real cloud calls.
