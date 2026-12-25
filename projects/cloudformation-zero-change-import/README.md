# CloudFormation to Terraform, with zero changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloudformation-zero-change-import-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Cloud stacks get changed by hand, and templates fall out of date. Moving such a stack
into Terraform can then replace a live database. This app writes the Terraform, shows where it
differs from a description of what is running, and refuses the import while its predicted plan shows a difference.

**Live demo: [cloudformation-zero-change-import-demo.tanglement.dev](https://cloudformation-zero-change-import-demo.tanglement.dev)**

The example data is invented. No cloud account is called.

![The plan for an example stack, showing where the code differs from what is running](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloudformation-zero-change-import/docs/main.webp)

## Try it

1. The page opens on the **Core stack**, marked **Blocked**. The database was encrypted after the template was written, so the plan says it would be destroyed and recreated.
2. Press **Change the code to match what is running**. The plan becomes 5 to import, 0 to add, 0 to change, 0 to destroy.
3. Type a name in **Your name** and press **Approve and import** (simulated).
4. Press **Delete the old stack**. The app refuses, because CloudFormation would delete the resources. Tick the box that begins **The stack was updated with** and press it again. It now says deleting is safe.
5. In the list at the top, pick the **Notifications stack**. Its custom resource stays in CloudFormation.

## What it does

| Part | What it does |
|---|---|
| Pick a stack | Three examples, or paste your own template and running state |
| The plan | Marks each supported resource as import only, would change, would destroy and recreate, or unverified |
| Import, then retire the old stack | Approval with a typed name, then a separate check before the old stack goes |
| Pull request description | A language model drafts it on request |
| Does it get it right? | Ten labelled cases, next to a shortcut that calls each stack ready |
| Claude skill | The procedure, written for a coding agent |

## How the AI is kept honest

- **The verdict comes from code, not from a model.** Python builds the plan and the refusals. The model is asked for pull request text. It is only as good as the running state you paste in.
- **The import is refused while the predicted plan shows a difference.** It also needs a name, which is not verified. The limit: a fixed list of attributes per type is compared, and one that the template leaves out, with no known default, is skipped.
- **The model's text gets a limited check.** It is dropped for some mistakes, such as naming `aws_s3_bucket.made_up`, writing "0 to destroy" when the plan destroys something, or calling a plan with differences "safe to apply". Other errors pass.
- **The page shows when code wrote the text.** It does so when no gateway is set, and when the check rejects a reply. Some cut-off or malformed replies make the request fail instead.
- **Retiring the old stack is checked apart from the import.** It answers "Refused" before an import. After one, it still refuses unless you tick the `DeletionPolicy: Retain` box or the template had that policy at import. The tick is taken on trust.

![The same stack after the code was changed to match what is running](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloudformation-zero-change-import/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  C[Command line] --> T
  A --> T[Read template] --> P[Compare with running state] --> H[HCL and predicted plan]
  P --> G[Import and retire checks]
  A --> N[Pull request text] --> M[Model gateway]
  N --> K[Check text against plan]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, PyYAML |
| Page | One static HTML file, no build step |
| Output | HCL with `import` blocks |
| AI | A chat completions gateway set by `LLM_GATEWAY_URL`, which picks the model |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn cfnimport.api:app --port 8080
```

As a command:

```bash
python -m cfnimport template.yaml running.json
```

## Technical details

- **Coverage:** RDS instances, S3 buckets with versioning, SQS queues, security groups and SNS topics. Other types stay in CloudFormation and do not block the rest.
- **Security groups:** outbound rules are not compared.
- **Templates:** Read as YAML, with short tags such as `!Ref`, so tab-indented JSON is refused. YAML aliases are rejected. Up to 60,000 characters and 60 resources.
- **The plan is predicted** from the running state you give it. On a real account, `terraform plan` has the last word.
- **Risks** such as port 22 open to `0.0.0.0/0` are kept, and listed once the plan is clean.
- **Privacy:** the last 20 recorded import attempts, with the typed name cut to 40 characters, are held in memory and anyone can read them at `/api/audit`. With a gateway set, asking for the model's text sends plan facts and the caller's address to the gateway.
- **Not included:** a database, reading cloud state, remote state setup, drift detection.
