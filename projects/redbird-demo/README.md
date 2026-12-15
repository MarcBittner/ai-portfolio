# redbird-demo: release console for a workflow runner

A release console for a workflow engine that ships to three places: a vendor cloud, a customer private VPC and an on-prem cluster. A release is promoted only if replaying 20 saved workflow runs on the new build reproduces the live release's output hashes, and only if the SLO error budget allows. Everything is **synthetic**: releases, runs, tenants, hashes and numbers are invented, and nothing is deployed anywhere.

Independent portfolio demo built for Redbird; not affiliated with Redbird and not their product.

## Why this fits Redbird

Redbird's pitch is workflows that can be inspected step by step and rerun deterministically, deployed to cloud, on-premises or a private VPC. The DevOps role (AWS ECS, RDS, EFS, S3, Terraform, Docker, GitHub, Python; multi-cloud and compliance) is about shipping that engine reliably. This demo makes the release gate match the product promise: the thing that blocks a deploy is a deterministic replay, not a hunch. It then shows the infrastructure side: a Terraform plan with blast radius and drift, one module with three target variants, and a compliance checklist per variant.

## Screens

1. **Pipeline**: six releases (two fail), six stages with time per stage, the Terraform plan for ECS service, RDS, EFS and S3 (adds, changes, destroys, blast radius, drift), and the real workflow and Terraform files in the repo.
2. **Determinism and SLO gate**: replay 20 saved runs against the live release and compare output hashes. Release `r-103` changes a rounding mode; four runs differ and the first differing step is `average`, so promote is blocked. Release `r-105` replays identically but its error budget is spent, so the SLO gate blocks it. `r-104` and `r-106` pass.
3. **Targets**: one module (`deploy/terraform/modules/runner`), three `.tfvars` variants, and a pass or fail checklist for encryption at rest, role-based access, backups, owner and alerts, computed from the variant files.

## Where AI is used

Nowhere in this demo. The engine is labelled "Rules engine (no model)". The replay, the gates and the checklist are tested code, and no model call is made.

## Technical details

- Python 3.11, FastAPI, Pydantic; a static single-page UI in `src/redbird_demo/static/index.html` (no package.json, no build step).
- `engine.py` is a small deterministic workflow runner (pull, clean, group, average or total, rank, export). Each step output is hashed; `replay()` runs the same saved inputs on two builds and reports the first differing step per run.
- `slo.py` restates slo-kit's error-budget arithmetic: budget = 1 - 0.999, burn = error ratio / budget, gate blocks at zero budget or p95 over 800 ms.
- `plan.py` reads a `terraform show -json` plan (including `resource_drift`) and computes blast radius by walking resource dependencies.
- `targets.py` parses the real `.tfvars` variants for the checklist.
- State is per visitor session (cookie), capped at 200 sessions, with a Reset button. State lives in memory.
- Terraform and `deploy/github-actions/release.yml` are shown, not applied. The workflow file is stored under `deploy/` rather than `.github/workflows/` so it does not run in this repo.
- Container follows DEPLOY.md: arm64-buildable, non-root, `$PORT`, `GET /health`, `oracle.conf`.

## Honest framing

No Redbird code, customers, logos or numbers are used. SOC 2 is not claimed; the checklist is an illustration.

## Run

```
pip install -e ".[dev]"
uvicorn redbird_demo.api:app --app-dir src --port 8080
pytest -q
```
