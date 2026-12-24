# Release check for Terraform plans and error budgets

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-plan-error-budget-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A team that runs software for shared construction drawings wants to release often without losing
anyone's work. This app reads each release plan before it goes out, holds the risky ones, and
rolls a bad one back.

**Live demo: [terraform-plan-error-budget-gate-demo.tanglement.dev](https://terraform-plan-error-budget-gate-demo.tanglement.dev)**

All data is invented and traffic is simulated.

![A release held because its plan would delete a live data store](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-plan-error-budget-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Check release**. REL-202 is held: its plan would delete a live cache and open its port to the internet. **Start rollout** stays off.
2. Press **Load corrected plan**, then **Check release**, then **Start rollout**. The release goes out at 5%, 25%, 50% and 100% of traffic.
3. Choose **REL-203**, press **Check release**, then **Start rollout**. Errors jump at 25% of traffic and it is rolled back. You see how much error budget it cost, next to the cost of a manual rollback.
4. Under **Post-incident reviews**, fill **Cause**, **Follow-up action** and **Owner**, then press **Close review**.
5. Choose **REL-204** and press **Check release**. It is held for broad access and a missing runbook, and a caution shows the monthly cost of the added GPU nodes.

## What it does

| Part | What it does |
|---|---|
| Releases waiting | Lists the four sample releases and their status |
| Terraform plan | Shows the plan as JSON; until the release has rolled out or back, you can edit it and check it |
| Findings | Says where each problem is, why it matters and what to do |
| Rollout | Shows errors and burn rate at each traffic step |
| Error budgets | Shows each service's allowed downtime and the share of it left this month |
| Post-incident reviews | Writes a timeline after a rollback and collects the follow-up |
| Delivery | Releases, lead time, failure share and time to restore over 30 days |

## Why it is built this way

- **The check reads the planned resource changes.** It judges the resources listed in the plan, not the release title. It only knows the patterns listed under Technical details, so other risks pass.
- **A held release is refused by the server.** The rollout call accepts only a release whose last check did not hold it, so the greyed button is not alone. Checking a different plan can clear a hold that came from the plan; a missing runbook or a spent budget still holds it.
- **Burn rate decides the rollback.** Burn rate is how fast the error budget is spent. Each step is measured against that service's own target, and at 14.4 times or more the release stops. In this demo the error rates are preset for each release, so editing the plan does not change them.
- **A review stays open until it is filled in.** The server needs a cause, a follow-up action and an owner that are not blank. It does not judge what they say.

![A rollout stopped at 25 percent of traffic with its burn rate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-plan-error-budget-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| S[Go HTTP server]
  S --> R[Plan rules and readiness]
  S --> C[Canary and burn rate]
  R --> M[(Board in memory)]
  C --> M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go, standard library `net/http` |
| Page | One HTML file with its styles and script inside, embedded in the binary |
| Data | Held in memory, seeded at start |
| Tests | Go `testing` |

## Run it

Needs Go 1.22 or later. Open http://localhost:8080 after the last command.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/terraform-plan-error-budget-gate
go test ./...
go run .
```

## Technical details

- **Data store rule:** holds a delete or replace of an `aws_db_instance`, `aws_rds_cluster` (not its cluster instances), DynamoDB table, S3 bucket, ElastiCache replication group or EFS file system.
- **Port rule:** holds a standalone security group ingress rule that opens a starting port other than 443 to `0.0.0.0/0`. Inline rules on a security group, IPv6 ranges and a range that starts at 443 are not caught.
- **Access rule:** holds an allow statement, written in a list of statements in a `policy` field, whose action is `*` or ends in `:*`.
- **Secret rule:** holds a text value in a flat `environment` map whose name contains `SECRET`, `PASSWORD` or `TOKEN`, unless it is empty or starts with `arn:aws:secretsmanager:`. Nested blocks inside the map are not read.
- **Cautions:** more nodes where the first instance type is one of the three `g5` types it has prices for, and a top-level `replicas` value below two. Nested replica counts are not read.
- **Service checks:** a missing runbook, burn-rate alert or tested rollback holds the release, as does a spent error budget. Under a quarter left is a caution.
- **State:** shared by all visitors and reset on restart or with the reset button.
- **Delivery figures:** start from 41 invented past releases and add the ones you run.
- **Tests:** cover the hold, rollout and rollback paths, the secret, access and GPU cost rules, and HTTP status codes.
- **Not included:** sign-in or a real cluster.
