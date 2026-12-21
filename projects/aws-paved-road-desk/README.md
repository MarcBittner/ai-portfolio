# AWS paved road desk

One way to get a service onto AWS that every team uses. The Terraform plan is checked and a named person approves it, the pipeline stops at the first failed stage, and alerts page on how fast the error budget is burning. New services start from a template instead of a copy of someone else's repo.

**Live:** https://aws-paved-road-desk.demo.tanglement.ai · All data is made up. Nothing touches a real cloud.

![Terraform plan audit with an unsafe database blocked](docs/screenshot.png)

## Try it (about three minutes)

1. **Terraform plan audit.** The page opens on a clean service module: ready for a person to approve. Press **Quick database for a demo**: encryption off, public, no backups, missing tags. Four findings, nothing to approve.
2. Press **Approve** with the name `claude` or an empty name: refused. Pick the clean plan again and type your own name: approved. The audit trail shows each step, chained by hash.
3. Press **Open SSH to the world** and **Cut the log bill**: both blocked, with the reason.
4. **Pipeline and alerts.** Run each commit. An unsafe database stops at policy checks; a canary that breaks production stops at the SLO check and is rolled back.
5. Pick **Bad deploy 50 minutes ago**: it pages. **Three-minute blip**: quiet. **Slow error leak**: a ticket, not a page.
6. **New service for developers.** Press **Create**. The request is read into a service name, language, SLO and database; the files come out of a template. The request for admin access is not granted.

## Why it is built this way

- Plans are checked by code against rules a reviewer can read, so every environment is built the same way and every approval is on record.
- One pipeline for every service means one place to fix a problem and one answer to "how do we ship".
- Alerts use two time windows so that a short blip does not wake anyone and a slow leak still gets noticed.
- The assistant only fills in the inputs of a template. It never writes Terraform freehand or approves its own work.

## Technical details

Python 3.11, FastAPI, one static page, no database. The audit log is in memory and resets on restart.

- `src/paveroad/rules.py`: checks over `terraform show -json` output: public S3, unencrypted or public databases, short backups, open admin ports, wildcard IAM, short log retention, missing owner, service and env tags.
- `src/paveroad/pipeline.py`: the seven stages as a model, not a CI server.
- `src/paveroad/slo.py`: multi-window burn-rate rules (14.4x over 1 h and 5 min, 6x over 6 h and 30 min, 1x over 3 days and 6 h) on a synthetic error series.
- `src/paveroad/scaffold.py`: request reading and the Terraform module call, pipeline and alert rules for a new service. Keyword-based, no model call.
- `src/paveroad/audit.py`: SHA-256 hash chain.

```sh
pip install -e '.[dev]'
uvicorn paveroad.api:app --port 8080
pytest -q
```
