# Region Recovery Promise Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://region-recovery-promise-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A software company promises its customers how fast it will be back after losing a cloud region, and how
much data may be lost. This app reads the real infrastructure files and says which of those promises
would hold tonight. Then it works out which changes to fund first.

**Live demo: [region-recovery-promise-desk-demo.tanglement.dev](https://region-recovery-promise-desk-demo.tanglement.dev)**

The container trucking platform, its contracts and its files are invented.

![Six recovery promises held against what the files would bring back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/region-recovery-promise-desk/docs/screenshot.png)

## Try it

1. The headline reads **0 of 6 recovery promises hold**. Click **Proof of delivery**. Its bucket has a copy rule that looks healthy. The bucket is encrypted, the rule does not mention that, and so nothing is copied. The page shows the lines in `main.tf`.
2. Press **Find the best plan**. With 4 engineer-days, four changes keep 3 of 6 promises, and nothing is gone for good. The column **Without it** says what each change is for.
3. Set **Engineer-days** to `5` and press **Find the best plan** again. Now 6 of 6 hold. Open **7 changes not funded, and why**: **Keep a small cluster running in us-east-2** is among them, because it keeps no further promise.
4. Press **Write these changes into the files**. You get a diff, and the changed files are read again from the start: 6 of 6, as planned.
5. Open the **recovery.yaml** tab, set `back_within` of the Dispatch board to `2h`, and press **Read the files again**. 5 of 6 hold. Set **Engineer-days** to `5` and press **Find the best plan**: now that small cluster is the one change to fund.

## What it does

| Part | What it does |
|---|---|
| Promise table | Time until each product is back, data lost, and the verdict against the contract |
| Detail of a promise | The lines of code that decide it, and the chain of steps that sets the time |
| What to fund first | The best set of changes for your days, dollars and people on shift, with a note for the board |
| The night itself | Every recovery step in order, with who does it and when |
| The files behind it | `main.tf`, `manifests.yaml` and `recovery.yaml`: edit, paste, open or download them |

## Why it is built this way

- **It reads the code, not the recovery document.** Stores, keys, backups, secrets, images and the cluster come from the Terraform. What each service needs comes from the Kubernetes manifests.
- **Doubt is never reported as safe.** A value the reader cannot work out makes the verdict **Cannot be told**. A time nobody measured in a drill is marked **never drilled**.
- **People are part of the plan.** A step needs a person for its first minutes and then runs by itself. With few people on shift, work waits, and the tightest promise goes first.
- **Saving data comes before contract value.** The plan first rescues what would be lost for good, then keeps the most contract value, then spends the least.
- **A prediction is proven.** Each change exists as an effect on the model and as text in your files. The tests check that reading the changed files gives the facts that were predicted, for each change and each pair.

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

Needs Docker, or Python 3.11 for the tests.

```bash
docker build -t region-recovery-promise-desk .
docker run -p 8080:8080 region-recovery-promise-desk
# tests
pip install -e ".[dev]"
ruff check src tests
pytest -q
```

## Technical details

- **Privacy:** the server stores no files. Each request carries its own, and your edits stay in your browser tab. Nothing is sent to a cloud account.
- **Judged:** RDS instances, S3 buckets, DynamoDB tables, AWS Backup plans, KMS keys, Secrets Manager, ECR, EKS, certificates and the S3 state backend.
- **Not judged:** Aurora, ElastiCache, SQS, EFS and volumes in the cluster count as unknown when a service uses them. Modules are not opened, and `for_each` names are not read. The page lists both.
- **Not checked:** IAM permissions, service quotas, free capacity in the recovery region, and the start window of backup jobs.
- **Times and prices:** they come from `recovery.yaml`. Set them from your own drill and bill.
- **Limits:** 150,000 characters in each file and 60 workloads. Small estates have every combination measured. Large ones use a search, and the page says so.
- **Not included:** sign-in, saved plans, a live connection to AWS or a cluster.
