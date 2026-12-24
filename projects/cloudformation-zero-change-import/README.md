# CloudFormation to Terraform, with zero changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloudformation-zero-change-import-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Old cloud stacks get changed by hand, and their templates fall out of date. Moving such a stack
into Terraform can then delete a live database. This app writes the Terraform, shows where it
differs from what is running, and refuses the import until the plan changes nothing.

**Live demo: [cloudformation-zero-change-import-demo.tanglement.dev](https://cloudformation-zero-change-import-demo.tanglement.dev)**

All data is invented: a classroom-supplies fundraising site. Nothing touches a real cloud.

![A blocked plan showing where the code differs from what is running](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloudformation-zero-change-import/docs/plan.png)

## Try it

1. The page opens on the **Core stack**, marked **Blocked**. The database was encrypted after the template was written, so applying it would destroy the database and create a new one.
2. Press **Change the code to match what is running**. The plan becomes 5 to import, 0 to add, 0 to change, 0 to destroy.
3. Type a name in **Your name** and press **Approve and import**.
4. Press **Delete the old stack**. It is refused, because CloudFormation would delete the data on the way out. Tick **The stack was updated with `DeletionPolicy: Retain` first** and press it again.
5. In the list at the top, pick the **Notifications stack** to see a custom resource that the app will not guess about.

## What it does

| Part | What it does |
|---|---|
| Pick a stack | Three examples, or paste your own template and running state |
| The plan | Each resource as import only, would change, or would destroy and recreate |
| Import and retire | Approval by name, then a separate check before the old stack goes |
| Pull request description | A language model drafts it on request |
| Does it get it right? | Ten labelled cases against the shortcut of converting and applying |
| Claude skill | The same procedure written for a coding agent |

## How the AI is kept honest

- **Code makes every decision.** The Terraform, the plan and every refusal come from tested Python. The model only writes the pull request text.
- **The text is checked against the plan.** It is thrown away if it names a resource that is not in the plan, calls a plan with changes safe, or gets the change or destroy count wrong.
- **The source is shown.** The page says whether a model or the code wrote the text. Without a model, the code writes it.
- **Accuracy is one button away.** Press **Run the labelled cases** to see the app and the shortcut side by side, by kind of case.

![Ten labelled cases, this app against converting and applying](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloudformation-zero-change-import/docs/eval.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> T[Read template] --> P[Compare with running state] --> H[Terraform and predicted plan]
  P --> G[Import and retire checks]
  A --> M[Language model] --> C[Check text against plan]
  P --> C
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, PyYAML |
| Page | One static HTML file, no build step |
| Output | Terraform with `import` blocks |
| AI | A language model behind a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn cfnimport.api:app --port 8080
```

The same check runs as a pipeline step, given a template and a JSON file of what is running:

```bash
python -m cfnimport template.yaml running.json   # exit 0 zero changes, 1 changes or unverified, 2 would destroy
```

## Technical details

- **Coverage:** RDS instances, S3 buckets with versioning, SQS queues, security groups and SNS topics. Anything else stays in CloudFormation and is listed with the reason.
- **Templates:** JSON or YAML with short tags such as `!Ref` and `!Sub`. YAML aliases are rejected.
- **The plan is predicted** from the running state you give it. The app does not call AWS. On a real account, `terraform plan` has the last word.
- **Why import first:** migrating and improving are separate changes. Risks such as an open SSH port are kept as they are and listed to fix afterwards.
- **Data:** there is no database. The last 20 import attempts are held in memory.
- **Not included:** real state import, remote state setup and drift detection after the move.
