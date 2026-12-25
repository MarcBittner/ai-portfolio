# Terraform gate for a patient database

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phi-database-terraform-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A Terraform plan says what will change before it changes. This gate reads the plan, blocks
certain changes that would expose or lose a database, drafts a fix and checks that fix.

**Live demo: [phi-database-terraform-gate.demo.tanglement.ai](https://phi-database-terraform-gate.demo.tanglement.ai)**

The plans, resources and people are invented. Nothing is applied to any cloud.

![A blocked change with two problems listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-database-terraform-gate/docs/main.webp)

## Try it

1. The page opens on a change that makes the members database public. It reads **Blocked**, with two problems.
2. Press **Draft the fix**, then **Use this fix and re-run the gate**. The plan passes.
3. Type a name and press **Approve apply**.
4. Reload the page and press **Try a bad fix**. It also turns off deletion protection, so it is rejected.
5. Choose **Tidy-up: rename the payments database** and see it blocked, then press **Run the labelled cases**.

## What it does

| Part | What it does |
|---|---|
| Pick a change | Loads a sample plan, or takes plan JSON you paste |
| Fix it | Drafts an edit, or asks a model for one, then checks it |
| Approve | Refuses while problems are open or no name is given |
| Does the gate get it right? | Runs 13 labelled cases beside a "block any delete" rule |

## How the AI is kept honest

- **A model's fix passes the same check as code.** It may only set listed attributes. Resources the plan marks unchanged are not reviewed again, so a bad edit to one can be accepted.
- **A blocked plan is refused approval.** The server reviews the plan sent with the approval. There is no login, nothing ties the approval to a real apply, and an empty list of changes is approved when a name is given.
- **The model's note is screened.** A note is replaced for some resource names the check takes as unknown, or for phrases such as "safe to apply" on a blocked change. Other wrong wording gets through.
- **Destroying a database has no drafted fix.** That problem stays listed for a person, and the plan cannot be approved while it is open.
- **The rules are narrow.** They match the exact open ranges for all addresses, so two half ranges pass. No rule looks at cluster style database resources. A replaced firewall rule is skipped, even one that opens the database.

![A bad fix rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-database-terraform-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Plan rules]
  R --> F[Drafted fix]
  A --> M[Model gateway]
  M --> V[Fix check]
  F --> V
  V --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional, reached through a gateway address |
| Data | Sample plans in code, no database |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. No key is needed.

```bash
cd projects/phi-database-terraform-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m phigate.evaluate
uvicorn phigate.api:app --port 8080
```

## Technical details

- **Checks:** public address, port 5432 open to all in ordinary security groups and rules, no storage encryption, backups under 7 days, deletion protection off, a parameter that turns forced encryption off, and a destroyed database. The gaps below apply.
- **Gaps:** an address setting that is missing from the plan passes. A replaced firewall rule or parameter group is not checked, and neither is the default security group type. A read replica is not checked for backups or deletion protection.
- **Citations:** each finding points to a HIPAA Security Rule safeguard. This is not a compliance statement.
- **Diff:** the Terraform text is rebuilt from the plan, not patched into your source files.
- **Privacy:** model requests carry resource names and findings, and the note request also the drafted edit, plus a network address. Do not paste a real plan.
- **Limits:** a plan over 100,000 characters once parsed is refused, and the audit log keeps 20 entries in memory.
- **Not included:** running Terraform, reading state and login.
