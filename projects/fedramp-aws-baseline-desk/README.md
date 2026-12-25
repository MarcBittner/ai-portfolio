# FedRAMP AWS Baseline Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fedramp-aws-baseline-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that runs cloud systems under an audit has to show that its rules are followed. This
desk fills in a service template from a short request, checks Terraform plans against a few
baseline rules, and compares what the code declares with what the account holds.

**Live demo: [fedramp-aws-baseline-desk-demo.tanglement.dev](https://fedramp-aws-baseline-desk-demo.tanglement.dev)**

All data is made up, and nothing connects to a real cloud account.

![The baseline desk with its service template, plan gate and drift check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fedramp-aws-baseline-desk/docs/main.webp)

## Try it

1. Press **Create** with the prefilled request. It is read as a database named ledger-db for prod. You see a module call, a pipeline file and an audit that says audit-ready. The backup days read 14, although the request says 30 (see Technical details).
2. Press **Try: public database, no backup**. Nothing is created, and the message names the words it refused.
3. Press **New service from the baseline module**: audit-ready. Then press **Quick database for a demo**: four controls fail. **Open SSH to the world to debug** and **Old image on a new host** each fail one.
4. Press **Run drift check**. It lists a database made public, shorter backups and log retention, and an SSH rule added outside Terraform. An old bastion image is in the patch queue.
5. Press **Run with no drift** to see the clean result.

## What it does

| Part | What it does |
|---|---|
| Blueprint to running service | Reads a request into service kind, name, environment and backup days, then fills a template |
| Plan gate | Checks a sample Terraform plan and marks each control PASS or FAIL |
| Drift and patch debt | Compares declared resources with a snapshot and lists hosts with old images |

The page offers four sample plans and one sample snapshot. The API also takes your own.

## Why it is built this way

- **The controls are short code, labelled with FedRAMP control ids.** One function holds the tests for SC-28, SC-7, AU-11, CP-9, AC-6, CM-8 and SI-2. It is a small subset, and each test looks at certain resource types and field spellings only.
- **Plan and snapshot go through the same control function.** The drift list itself compares only some fields: a changed port number does not show as drift.
- **A request fills a fixed template.** The words choose the kind, name, environment and backup days, with no model. Refusal works on a word list, so "publicly accessible database" is not refused, although the template still writes no public setting.
- **Backups are set to 7 days or more.** A request for 1 day is raised to 7 without a message.

![The drift check with changed resources, findings and the patch queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fedramp-aws-baseline-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Request reader and template]
  A --> P[Control checks]
  A --> D[Drift compare]
  S -->|built plan| P
  D -->|live resources| P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| State | No database |
| Tests | pytest |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/fedramp-aws-baseline-desk
pip install -e ".[dev]"
pytest -q
uvicorn fedbase.api:app --port 8080
```

## Technical details

- **Known fault:** the backup pattern matches "30 day" and "30d" but not "30 days", which falls back to 14. One test expects 30 and fails for this reason.
- **The audited plan is a stand-in.** The app builds it from the request, and no Terraform runs. For a database it holds a log group and a database; for other kinds, the log group only.
- **The pipeline file is a draft.** It calls a `fedbase` command that this project does not ship.
- **Replaced resources are skipped.** A plan change that includes a delete is not checked, so a replacement can read as audit-ready.
- **Gaps in the checks:** inline security group rules, IPv6 ranges, a rule for all protocols written as port 0, and a policy that writes its wildcard action with no space after the colon all pass. Resource types the checks do not know pass too.
- **Network rule:** an ingress `aws_security_group_rule` open to `0.0.0.0/0` fails if its port range holds 22, 3389, 5432 or 3306.
- **Image age:** the check reads a field named `ami_age_days`. The samples set it; a Terraform plan does not provide it by itself.
- **Drift fields:** encryption, public access, backup and log retention, address ranges, bucket ACL, key id and tags, plus missing and unmanaged resources.
- **Input:** a request of 3 to 300 characters. Very large plans and snapshots are turned away. An ingress rule open to `0.0.0.0/0` with both port values set to null makes the request fail.
- **App endpoints:** `GET /`, `GET /health`, `GET /api/samples`, `POST /api/audit`, `POST /api/drift` and `POST /api/request`, plus the framework's own documentation pages.
