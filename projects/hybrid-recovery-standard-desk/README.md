# hybrid-recovery-standard-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://hybrid-recovery-standard-desk-demo.tanglement.dev

![recovery drill and remediation list](docs/screenshot.png)

A lender runs loan and payment services partly in Azure and partly in its own data centre. The person who owns that platform has to say what survives losing a region, and what to fix first. This desk runs that drill, ranks the gaps, and blocks infrastructure changes that would open new ones. All the data is invented.

## Try it

1. Open the page. Under **Failure drill**, with **Azure East US 2 region** selected, you read `0 of 4 services meet their recovery target`.
2. Press **Plan every fix**. It reads `4 of 4 services meet their recovery target` and no gaps are open.
3. Press **Reset**, then choose **Company data centre** under **Lose**. Borrower payments and Regulatory reporting miss their target, because the loan ledger server has one copy.
4. In **Remediation list, highest risk first**, tick the first box. The open gap count drops from 23 to 22 and the row is struck through.
5. Under **Guardrail for Terraform plans**, press **Check plan**. The sample change is blocked with 3 violations.

## Why it is built this way

- One standard per tier sets recovery time, data loss, restore testing and redundancy. The drill, the gap list and the plan check all follow it, so a review and a pipeline do not argue.
- A shared part takes the strictest tier of the services behind it. A key vault used by a tier 1 service is a tier 1 key vault.
- Gaps are ranked by how many services sit behind them, weighted by tier, then by effort. The one cluster everything runs on comes first.
- The service is one Go binary with no dependencies, so the same program serves the page and runs as a check in a pipeline.

## Technical details

- Go 1.22, standard library only: `net/http` JSON API, page embedded with `embed`, plain JavaScript.
- `internal/estate` holds the standard, the gap ranking and the failure drill. `internal/plancheck` reads `terraform show -json`. `cmd/recoverydesk` serves, or checks a plan and exits 1 on a violation.
- Plan rules cover storage redundancy, SQL zone redundancy, key vault purge protection, Kubernetes node zones, active-active VPN gateways, and `tier` and `owner` tags.
- Tests cover the ranking, the drill before and after every fix, the plan rules and the HTTP routes.
- Not included: reading a live Azure subscription, sign-in, saved plans. Times are planning figures, not measurements.

```sh
go run ./cmd/recoverydesk check examples/plan.json; go run ./cmd/recoverydesk
```
