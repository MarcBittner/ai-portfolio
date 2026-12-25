# AWS and EKS change review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-eks-change-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)
![Spring Boot 3](https://img.shields.io/badge/Spring_Boot-3-6DB33F?logo=springboot&logoColor=white)

A platform architect cannot read every line of every change that many teams make to AWS
accounts and Kubernetes clusters. This desk reads the Terraform plan for a change, lists the
rules it breaks, and tells the author why each rule exists.

**Live demo: [aws-eks-change-review-desk-demo.tanglement.dev](https://aws-eks-change-review-desk-demo.tanglement.dev)**

All teams, changes and incidents are invented.

![The review queue with a blocked change and its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-eks-change-review-desk/docs/main.webp)

## Try it

1. Open the page. In **Review queue**, CHG-214 is already selected, marked "Blocked", with 8 findings.
2. Press **Apply automatic fixes**. The verdict becomes "Changes requested", one finding is left (no alarm), and the estimated monthly cost goes up.
3. Press the CHG-219 row, then **Apply automatic fixes**. It stays "Blocked": replacing a data store needs a migration plan.
4. Press **Check your own plan**, **Load sample plan**, then **Review plan**. You get 8 findings from raw plan JSON.
5. In the box, change the database's "multi_az" from false to true and press **Review plan** again. Finding DATA-01 is gone.

## Screens

| Screen | What it does |
|---|---|
| Review queue | Six invented changes with verdict, findings and monthly cost change |
| Check your own plan | Reviews the plan JSON you paste, for a chosen account and service tier |
| Standards | The 15 rules, the reason for each and which queued changes break it |

Each reviewed change also has a comment written out for its author.

## Why it is built this way

- **It reads the plan, not the code.** The input is the `resource_changes` list from `terraform show -json`, which shows replacements and deletions. The limit: a resource type that no rule names passes with no finding.
- **The same input gets the same verdict.** The rules are plain Java, not a language model. The limit: the account and tier you send are part of the input, and they change which rules apply.
- **Some findings have no automatic fix.** A recovery region, a narrower IAM policy or a data migration stays with a person. The limit: the preview edits a copy of the plan, and its fixes write set values, such as placeholder subnet names.
- **"Approve" means no blocking or change rule fired, not that the change is safe.** The limit: SSH open over IPv6, a separate security group rule resource, or a role's inline policy passes today.

![A pasted plan with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-eks-change-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[Spring Boot API]
  S[bin/review-plan.sh] --> A
  Q[Queue file] --> A
  A --> R[Plan reader]
  R --> U[15 rules and price table]
  U --> O[Verdict, findings, cost, comment]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML and JavaScript |
| API | Java 21, Spring Boot 3 |
| Data | A JSON queue shipped with the app, no database |
| Tests | JUnit |

## Run it

Needs JDK 21 and Gradle 8. Then open port 8080.

```bash
cd projects/aws-eks-change-review-desk
gradle test bootJar
java -jar build/libs/app.jar
```

The same review can gate a pipeline with `bin/review-plan.sh`, which needs `curl` and `jq`.
Pipe the plan JSON into it, name the account, and set `REVIEW_URL` if the service is
elsewhere. It exits 0 only for "Approve". A rejected request or an unreachable address gives 2.

## Technical details

- **Verdicts:** one blocking finding gives "Blocked", otherwise one change finding gives "Changes requested". Notes alone still give "Approve".
- **Areas:** resilience, zero downtime, disaster recovery, security, observability and FinOps.
- **Privacy:** a pasted plan is reviewed in memory and the app does not save it.
- **Limits:** a plan with more than 500 resources is refused, as is one with no `resource_changes`.
- **Cost:** a small fixed price table. It prices EKS clusters, NAT gateways, EBS volumes, and node groups and RDS instances of a few types; the rest counts as zero. It compares before and after and is not a bill.
- **Tests:** JUnit for the sample changes, the automatic fixes and the HTTP API, including bad input.
- **Not included:** sign-in, saved review history and reading live AWS accounts.
