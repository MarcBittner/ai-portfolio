# AWS environment promotion gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://aws-env-promotion-gate-demo.tanglement.dev

![a change blocked from dev, staging and production, with its findings](docs/screenshot.png)

A team runs the service veterans use to check the status of a claim. One careless infrastructure change can expose their records or delete the database. This demo reads the proposed Terraform, says what is wrong and how to fix it, and only lets a clean change move from dev to staging to production. All data is invented and nothing touches AWS.

## Try it

1. The page opens on **Open the database so a developer can debug**. It says **Blocked. Nothing can be deployed.** and lists two findings.
2. Press **Fix: Limit the rule to the private network**, then **Fix: Remove the public address**. The verdict changes to **Checks passed. Ready for dev.**
3. Tick **Fail the health check** and press **Deploy to dev**. Dev shows **Rolled back** and the log says the previous release was restored.
4. Untick it. Press **Deploy to dev**, **Deploy to staging**, then **Promote to prod**. The verdict reads **Released to production.**
5. Under **Change to review** pick **Tidy up: rename the database**. It breaks no security rule, but Terraform would replace the database and start empty, so it is blocked.

## Why it is built this way

- Each change is checked once per environment with that environment's values, so a setting that is fine in dev can still be caught in production.
- The server runs the checks again on every deploy and enforces the order. A disabled button is not a control.
- Replacing or destroying a database or bucket blocks on its own, because no security rule would notice it.
- Fixes are plain edits to the Terraform text that you can read, then they go through the same checks.

## Technical details

- Python 3.11 and FastAPI. Terraform is parsed with `python-hcl2`. The page is plain HTML and JavaScript.
- Rules cover security groups, RDS, S3, IAM policies, EKS and load balancer listeners, each tagged with a NIST 800-53 control.
- The plan compares resources in the edited file with the built-in live file. It is not `terraform plan`: it knows only simple `var.name` references and no modules, state or provider defaults.
- Deploys, health checks, rollback and monthly prices are simulated. The server keeps no state.
- The same checks run from the command line with `python -m envgate main.tf`, exit code 1 on a blocked change. `deploy/github-actions.yml` is an example pipeline that uses it.
- Tests: pytest covers the rules, the fixes, the plan, the promotion order and the API.
- Not included: sign-in, CloudFormation, real AWS calls.

```sh
docker build -t aws-env-promotion-gate . && docker run -p 8080:8080 aws-env-promotion-gate
```
