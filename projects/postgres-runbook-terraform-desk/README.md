# postgres-runbook-terraform-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://postgres-runbook-terraform-desk-demo.tanglement.dev

![fleet of five databases with warnings and a runbook](docs/screenshot.png)

A payments company runs its Postgres databases on AWS, and much of the upkeep is done by hand from a checklist. This desk shows which databases need attention, runs each checklist as automation that undoes itself when a step fails, and reviews the matching infrastructure code change. The databases are invented and nothing touches a real cloud.

## Try it

1. Press **Reset the fleet** and read **1 · Postgres fleet on AWS**. `payments-api` is at 91% CPU and `events-store` is nearly out of disk and close to the transaction id limit.
2. Choose **payments-api** and **Scale up the instance class**, then press **Dry run**. Every step says what it would do and nothing changes.
3. Tick **inject a failure at the last step** and press **Apply**. The last step fails, earlier steps are undone and the outcome is **rolled back**.
4. Untick it and press **Apply** again. The outcome is **applied** and `payments-api` turns green.
5. Under **3 · Infrastructure as code: the Terraform gate**, press **Same resize, but apply_immediately is on** (needs approval), then **Tidy-up: lower allocated storage on the events database** (blocked, because it would destroy the database).

## Why it is built this way

- Every runbook step has a check, an action, a verification and an undo, so a half finished change does not stay half finished.
- Dry run comes first and changes nothing.
- A change made by runbook must also land in Terraform, so the gate reads the plan and decides before it is applied.

## Technical details

- Python 3.11, FastAPI, one static page.
- The gate reads the JSON form of a Terraform plan and returns apply, needs approval or blocked, with a reason and a fix.
- Tests (pytest) cover fleet warnings, dry run, apply, rollback, refused runbooks, gate verdicts and the API.
- Not included: a real database or cloud account. The fleet, plans and runbook effects are simulated, shared by all visitors and reset on restart.

```sh
docker build -t postgres-runbook-terraform-desk . && docker run -p 8080:8080 postgres-runbook-terraform-desk
```
