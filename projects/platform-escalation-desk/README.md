# platform-escalation-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://platform-escalation-desk-demo.tanglement.dev

![escalation desk with a checked Terraform change](docs/screenshot.png)

A platform team keeps benefits administration software running, and the support desk hands it the problems it cannot solve: a service that keeps restarting, logs that vanished, a database with no backups. This desk shows the evidence, lets an engineer fix each one as an infrastructure change that is checked before it is applied, and writes the incident notes. All services and incidents are invented.

## Try it

1. Press **Reset sample data**, then pick **Enrollment API tasks keep restarting**.
2. Type `768` in **Task memory (MiB)** and press **Check change**. Two checks fail and **Apply change** stays off.
3. Type `1024` and press **Check change**. You see the one-line Terraform change, five passing checks and the added monthly cost.
4. Press **Apply change**. The alert reads **Resolved** and the services table shows 1024.
5. Press **Write incident notes** for a root cause analysis and a runbook entry for Tier 1.

## Why it is built this way

- The Terraform file is the only record. The table, the checks and the change are all read from it, so the screen cannot drift from the infrastructure code.
- A change is refused unless the task size is valid, retention and backups meet the standard, and it actually clears the alert. The server enforces this, not the button.
- A language model may word the incident summary. Code rejects text that names the wrong service or adds a number, and a plain template is used instead. The evidence, cause and runbook are never written by the model.

## Technical details

- Python 3.11 and FastAPI, one plain HTML page, no database.
- `infra/` holds Terraform for ECS Fargate services, CloudWatch logs and alarms, and RDS PostgreSQL.
- Applying changes an in-memory copy of the file. Nothing is sent to a cloud account, and telemetry is sample data.
- Cost covers compute only, at approximate on-demand rates.
- Tests cover the single-service edit, each check, the three fixes and the model text rules.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, Terraform state, a real plan against AWS. Data resets on restart, and visitors share it.

```sh
docker build -t platform-escalation-desk . && docker run -p 8080:8080 platform-escalation-desk
```
