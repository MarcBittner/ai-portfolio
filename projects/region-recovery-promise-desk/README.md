# Region Recovery Promise Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://region-recovery-promise-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A software company promises its customers how fast it will be back after losing a cloud region, and how
much data may be lost. This app reads the infrastructure files and says which promises
would hold tonight. Then it says which changes to fund first.

**Live demo: [region-recovery-promise-desk-demo.tanglement.dev](https://region-recovery-promise-desk-demo.tanglement.dev)**

The container trucking platform, its contracts and its files are invented.

![Six recovery promises held against what the files would bring back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/region-recovery-promise-desk/docs/screenshot.png)

## Try it

1. The headline says that 0 of 6 recovery promises hold. Open **Proof of delivery**. Its bucket has a copy rule that looks healthy. But the bucket is encrypted, the rule does not say so, and nothing is copied. The page shows the lines in `main.tf`.
2. Press **See what to fund first**, then **Find the best plan**. With 4 engineer-days, four changes keep 3 of 6 promises, and no data is gone for good. The column **Without it** says what each change is for.
3. Set **Engineer-days** to `5` and press **Find the best plan** again. Now 6 of 6 hold. Open the 7 changes not funded: the small cluster in us-east-2 is among them, because it keeps no further promise.
4. Press **Write these changes into the files**. You get a diff, and the changed files are read again: 6 of 6, as planned.
5. Open the **recovery.yaml** tab, set `back_within` of the Dispatch board to `2h`, and press **Read the files again**. 5 of 6 hold. Press **Find the best plan** again: now that small cluster is the one change to fund.

## What it does

| Part | What it does |
|---|---|
| Promise table | Time until each product is back, data lost, and the verdict against the contract |
| Detail of a promise | The lines of code that decide it, and the chain of steps that sets the time |
| What to fund first | The best set of changes for your days, dollars and people on shift, with a note for the board |
| The night itself | Every recovery step in order, with who does it and when |
| The files behind it | `main.tf`, `manifests.yaml` and `recovery.yaml`: edit, paste, open or download them |

## Why it is built this way

- **It reads the code, not the recovery document, as far as the code goes.** Stores, keys, backups, secrets, images and the cluster come from the Terraform. What each service needs comes from the manifests. Promises, prices and measured times come from `recovery.yaml`.
- **Doubt is not called safe, for the resources named under Technical details.** A copy behind a `count` nobody can read, a store address inside a secret, a called service that is not in the file: each blocks the verdict **Kept**. One gap: next to a visible store, a second one hidden in a secret goes unnoticed. Name it under `uses`.
- **People are part of the plan, by a simple rule.** A step needs a person for its first 10 minutes, or throughout if it is handwork. With few people on shift, work waits, and the tightest promise goes first.
- **Saving data comes before contract value, among the ready-made changes.** Then the plan keeps the most contract value, then it spends the least.
- **A prediction is checked, on the sample files.** The tests write a change, read the files again and compare the facts, for each change and each pair that fits together. No test runs Terraform.

![A funded plan with the reason for each change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/region-recovery-promise-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[main.tf] --> J[judge.py: copied, lost or unknown]
  K[manifests.yaml] --> J
  R[recovery.yaml] --> J
  J --> S[schedule.py: steps and people] --> V[verdict.py: promises]
  J --> F[fixes.py: possible changes]
  F --> P[planner.py: best set in budget] --> S
  F --> W[Changed files] --> J
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Readers | python-hcl2 for Terraform, PyYAML for manifests |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Tests | pytest and Ruff |

## Run it

Needs Docker. The tests need Python 3.11.

```bash
docker build -t region-recovery-promise-desk .
docker run -p 8080:8080 region-recovery-promise-desk
# tests
pip install -e ".[dev]"
python -m ruff check src tests
pytest -q
```

## Technical details

- **Privacy:** the server reads your files and stores none. They stay in your browser tab.
- **Judged:** RDS instances, S3 buckets, DynamoDB tables, AWS Backup plans, KMS keys, Secrets Manager, ECR, EKS, certificates and the S3 state backend.
- **Not judged:** Aurora, ElastiCache, SQS, EFS and volumes in the cluster count as unknown when a service uses them. Modules are not opened, and `for_each` names are not read. The page lists both.
- **Not checked:** IAM permissions, service quotas, free capacity in the recovery region, the start window of backup jobs, and the price of data transfer.
- **Times and prices:** set them in `recovery.yaml` from your own drill and bill. A time that is left out is estimated and marked **never drilled**.
- **Limits:** 150,000 characters in each file and 60 workloads. Small estates have every combination measured. Large ones use a search, and the page says so.
- **Not included:** sign-in, saved plans, a live link to a cloud.
