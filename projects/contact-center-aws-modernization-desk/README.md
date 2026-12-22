# contact-center-aws-modernization-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://contact-center-aws-modernization-desk-demo.tanglement.dev

![what runs today and the migration plan](docs/screenshot.png)

A company that runs AI tools for contact centers often inherits a client environment built by hand in the AWS console: one availability zone, no database backup, SSH open to the internet. This desk lists what is wrong, plans the move to shared Terraform modules, prices it, and checks later changes against the same standard. The clients, servers and figures are invented.

## Try it

1. Read **1. What runs today**: 9 problems and $2,049 a month for the retail client.
2. Press **Plan the migration**. **Monthly after** reads $1,418, **EKS nodes** reads 6 and **Standards check** reads Pass. Below are six waves, each with its cutover, the check that lets you go on and its rollback.
3. Set **Client environment** to the health insurer and **Peak call volume next season** to **3x today**. The plan moves to us-gov-west-1 with three zones, 35 days of backups and 16 nodes, at $2,152 a month.
4. Under **Terraform**, pick `modules/database/main.tf` in **File**.
5. Press **Load a risky change**, then **Check Terraform**. The merge is refused with 7 problems, each with its line and fix.

## Why it is built this way

- One set of modules serves every client. A regulated client changes values (region, zones, retention), not code, so the standard cannot drift between environments.
- The existing recordings bucket is imported, never recreated, because it already holds data.
- The old database stays read-only for a week after cutover, so going back is a connection string change.
- A language model can draft the review note, but code checks its figures, region and rollback. If the draft fails, you get a fixed template and the screen says so.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one HTML page, no database.
- Five Terraform modules in [`terraform/modules`](terraform/modules): network with flow logs, EKS, RDS PostgreSQL with cross-region backup copies, Redis, recordings bucket with a narrow pod role. The generated root passes `terraform validate` and `terraform fmt -check` (Terraform 1.9, AWS provider 5).
- The standards check is a small reader for Terraform blocks. It covers open ports, database encryption, zones, backups and passwords, cache encryption, public buckets, wildcard IAM actions and default tags. It does not evaluate variables or expressions and is not a replacement for `terraform plan` or a full policy scanner.
- Tests cover the generated Terraform against the check, module inputs, the risky sample, sizing and the note checks.
- Not included: nothing is applied to any AWS account, the server inventory is a fixed sample, prices are rounded list prices, and the regulated profile is not a FedRAMP or NIST assessment.

```sh
docker build -t ccdesk . && docker run --rm -p 8080:8080 ccdesk   # then open http://localhost:8080
```
