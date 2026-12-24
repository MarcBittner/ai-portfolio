# Audit trail gap tracer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://audit-trail-gap-tracer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company must keep a record of who did what in its cloud, and an auditor will test it. Logging
can look switched on while records are never written, or can be erased by the people they describe.
This app reads a Terraform plan and shows where, and what to fix first.

**Live demo: [audit-trail-gap-tracer-demo.tanglement.dev](https://audit-trail-gap-tracer-demo.tanglement.dev)**

The sample accounts, buckets and applications are invented.

![Audit paths traced from source to storage, with the failing cells](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audit-trail-gap-tracer/docs/screenshot.png)

## Try it

1. Under **Audit paths**, select the **FAIL** under **Complete** for *Application audit events*. A subscription filter forwards only `WARN` events, so the rest never reach storage.
2. Press **Try to erase the trail as platform-admin**. 27 of 33 moves succeed. `cloudtrail:StopLogging` is refused, but `cloudtrail:PutEventSelectors` is allowed.
3. Press **Apply sprint 1**. No path is losing records any more, and 15 moves still succeed.
4. Press **Apply all**. All four paths pass and no move succeeds.
5. Press **Write decision record**, then **Download .md**.

**Reset sample data** starts over. Change **Squad engineer-days per sprint** to 3 and the backlog spreads over more sprints.

## What it does

| Part | What it does |
|---|---|
| Plan, Attacker, Retention required, Day of audit window | The inputs. The answer changes with them |
| Trace your own plan | Upload or paste `terraform show -json` output |
| Audit paths | Recorded, delivered, complete, locked, retained, tamper-proof and provable, per source |
| Attack | Each API call the principal could use, allowed or refused, with the statement that decided |
| Squad backlog | Changes ordered by what cannot be got back, fitted to sprints, each with Terraform and its trade-off |
| Questions an investigator will ask | Whether each can be answered from what is kept |
| Decision record | Decision, sequence, remaining gaps and the evidence command for each control |

## Why it is built this way

- **Order follows what cannot be recovered.** Records never written come before records that can be erased, then early expiry, then proof. A change waits for the changes it needs.
- **Doubt counts against the defender.** A policy missing from the plan is shown as unknown, never as a pass. A deny whose condition cannot be evaluated is not credited.
- **AWS rules that change the answer are modelled.** Compliance mode binds the account root. Governance mode can be bypassed. KMS keys cannot be destroyed from another account. An SCP nobody attached protects nothing. A role that an SCP exempts must itself be guarded.
- **A change is judged by the same tracer.** Applying it edits the traced model and evaluates again. The backlog lists what each change turns to pass because the tracer saw it.
- **The samples are real plans.** Both come from `terraform plan` on the files in `terraform/`, with account IDs made up.

![Attack moves with the deciding statement for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audit-trail-gap-tracer/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Plan JSON] --> F[facts.py: resources and links]
  F --> E[engine.py: paths, moves, backlog]
  I[iam.py: policy evaluation] --> E
  X[fixes.py: proposed changes] --> E
  E --> R[record.py: decision record]
  E --> A[FastAPI] --> B[Browser]
  E --> C[cli.py: CI gate]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | Plain HTML, CSS and JavaScript, no build step |
| Input | Terraform plan JSON (the samples use Terraform 1.9 and AWS provider 5.100) |
| Tests | pytest and ruff |

No database and no AI model.

## Run it

Needs Python 3.11.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m auditpath.cli src/auditpath/sample/leaky.tfplan.json   # exit 1: gaps found
python -m uvicorn auditpath.main:app --port 8080
```

Or `docker build -t audit-trail-gap-tracer . && docker run -p 8080:8080 audit-trail-gap-tracer`.

## Technical details

- **Privacy:** nothing is stored. The plan and the applied changes travel with each request, so visitors cannot see each other and a restart loses nothing. A plan can hold sensitive values, so do not paste a real one into a public demo.
- **Conventions:** tag PHI buckets `DataClass = "phi"` and application audit log groups `AuditSource = "application"`. A provider alias counts as another account only if it has its own `assume_role`, `profile` or `allowed_account_ids`.
- **Best input:** a plan against existing state. On a first plan, a policy built from computed ARNs is unknown and shows as unverified.
- **Limits:** one trail; delivery from CloudWatch through Firehose to S3 only; 2 MB and 1000 resources per plan.
- **Not modelled:** role chaining, a principal granting itself rights (except to an SCP-exempt role), permissions boundaries, SCP allow lists, the management account, `kms:DisableKey`, lifecycle prefix filters (any expiry rule counts), and records already written before a change.
- **Control references** in the decision record are a typical mapping. Confirm them with a compliance engineer.
- **Tests:** policy cases worked out by hand, both real plans, each failure and its fix, unknown policies, bad and oversized input, and the API.
