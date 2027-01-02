# Cloud rule go-live check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-rule-go-live-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-1.17-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)
[![OPA](https://img.shields.io/badge/OPA_Rego-1.23-7D9199?logo=openpolicyagent&logoColor=white)](https://www.openpolicyagent.org/)

A new cloud rule can stop releases by surprise. This app tests it first on every team's Terraform plan: who stops, who is fine, who cannot be judged.

**Live demo: [cloud-rule-go-live-check-demo.tanglement.dev](https://cloud-rule-go-live-check-demo.tanglement.dev)**

Made-up teams and services. No cloud account is connected.

![One line with the count, then stopped services first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-rule-go-live-check/docs/screenshot.png)

## Try it

1. Keep **The rule** on "No stored file can be read by strangers." and press **Test the rule on all 16**. You read: "Live today, this rule stops 6 of 16 releases. 8 are fine. 2 cannot be judged from their plans."
2. Press **Photo upload**. Its access policy is only written during apply. You see the Terraform change, and the one line of the second plan that differs.
3. Press **Copy the note for this team**: four sentences to send.
4. Choose "Every database can be brought back after a mistake." and press the button again. Now 5 stop, mostly other services.

## What it does

| Part | What it does |
|---|---|
| The count and rows | One line, then each service with a plain reason |
| An opened row | Needs, deciding line, fix, second plan, note |
| Check line | Rules against hand answers and exam plans |

## Why it is built this way

- **Three answers, never two.** A policy naming its own new bucket is unknown in the plan. Looking only for bad values would pass it.
- **Unknown is not the end.** Such a policy on a bucket that restricts public policies is still fine. Otherwise the row gives a way out, planned again.
- **Settings are read together.** Bucket with account, backups with deletion, sign-in condition with member.
- **Fast enough to try.** All 16 plans go through one `opa eval` call, under a second on half a core.

For one-setting rules, start with scanners such as Checkov and Trivy. This is for promises that hang on several.

![An opened row with the deciding line and the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-rule-go-live-check/docs/detail.png)

| Promise | Amazon: what has to hold | Google: what has to hold |
|---|---|---|
| Files | Policy grants only to fixed values, or `restrict_public_buckets` on bucket or account [1] | No `allUsers` or `allAuthenticatedUsers`, or `public_access_prevention` enforced [2] |
| Databases | `backup_retention_period` 7+, and `deletion_protection` or not `delete_automated_backups` [3] | Point-in-time recovery (PostgreSQL) or `binary_log_enabled` (MySQL), 7+ log days, `settings.deletion_protection_enabled` or `retain_backups_on_delete` [4] |
| Releases | Trust policy tests the `sub` claim for one repository [5] | `attribute_condition` or the member names one repository [6] |

Sources: [1] [S3 public access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html), [2] [bucket prevention](https://docs.cloud.google.com/storage/docs/public-access-prevention), [3] [deleting](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_DeleteInstance.html), [RDS arguments](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/v6.75.0/website/docs/r/db_instance.html.markdown), [4] [Cloud SQL arguments](https://raw.githubusercontent.com/hashicorp/terraform-provider-google/v8.12.0/website/docs/r/sql_database_instance.html.markdown), [5] [sign-in claims](https://raw.githubusercontent.com/github/docs/main/content/actions/reference/security/oidc.md), [6] [pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines).

## The exam

A Claude model wrote 30 plans from the promises and public documents, never the rules. One run: 25 right, 0 wrong, 5 left to a person. No rule was changed afterwards.

- case02: a `for_each` module's policy was not tied to its bucket.
- case07, case09: bucket prevention unset. Expected "stopped".
- case13: Aurora and DynamoDB are not read. Expected "fine".
- case19: log days unset. Expected "fine".

All 48 hand answers match; one author wrote both.

## Who runs it this way

[Open Policy Agent's Terraform guide](https://raw.githubusercontent.com/open-policy-agent/opa/main/docs/docs/terraform.md) puts Rego on the plan as JSON and warns that values may be unknown. The [plan format](https://raw.githubusercontent.com/hashicorp/web-unified-docs/main/content/terraform/v1.14.x/docs/internals/json-format.mdx) marks them. HCP Terraform can let a rule [advise before it blocks](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/policy-enforcement/manage-policy-sets).

In month one, advise on all plans. Review "cannot be judged" rows weekly with teams. Bind a team when its list is empty. A [reusable workflow](docs/reusable-workflow.yml) shows the call. It has not been run.

## Architecture

```mermaid
flowchart LR
  T[Terraform folders] -->|data/plan.py| J[plan JSON]
  B[Browser] --> A[FastAPI]
  A -->|one opa eval| R[Rego rules]
  J --> R
  A --> C[compare.py: fixes]
```

## Stack

| Layer | Choice |
|---|---|
| Rules | Open Policy Agent 1.23.3, Rego |
| Plans | Terraform 1.17.3, hashicorp/aws 6.75.0, hashicorp/google 8.12.0 |
| App | Python 3.11, FastAPI, Uvicorn, plain HTML and JavaScript |
| Container | Docker |

## Run it

Needs Python 3.11 and Linux.

```bash
cd projects/cloud-rule-go-live-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
sh get-opa.sh .venv/bin
pytest
python -m golive
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing a visitor does is stored.
- **Limits:** only kinds the rules name are read. CDNs, signed links, access points, object permissions and Deny statements are mostly uncovered. The account record is typed in.
- **Limits:** a plan misses hand changes. No restore was tried; only a restore proves a backup. No Azure, CDK or Pulumi. Pinning a repository by name passes.
- **Data:** real plans, made-up credentials, trimmed by `data/plan.py`.
- **Tests:** 51 Rego tests cover 84% of rule lines. pytest checks every answer and fix.
- **Sources:** Amazon, Google and HCP Terraform pages: search excerpts only.
- **Assumption:** a final snapshot alone is not enough, since a manual deletion can skip it.
- **Left out:** sign-in, uploads, rule editor, scores, charts: one job only.
- **Main choice:** judge plans. The option not taken, reading `.tf` files, misses computed values.
- **Ten times larger:** one `opa` call per team.
- **Personal data:** none held, so no data protection duty arises.
