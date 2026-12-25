# Recovery standard desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hybrid-recovery-standard-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A lender runs its loan and payment services partly in Azure and partly in its own data centre. The person who owns that setup has to say what survives losing a site, and what to fix first. This desk plays out the loss, ranks the gaps, and flags resources in a Terraform plan that break a few safety rules.

**Live demo: [hybrid-recovery-standard-desk-demo.tanglement.dev](https://hybrid-recovery-standard-desk-demo.tanglement.dev)**

The company, its services and all figures are invented.

![The failure drill showing which services miss their recovery target](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hybrid-recovery-standard-desk/docs/main.webp)

## Try it

1. Open the page. Under **Failure drill**, **Azure East US 2 region** is selected and the summary reads "0 of 4 services meet their recovery target. 23 gaps open, about 99 engineer days."
2. Press **Plan every fix**. All 4 services now meet their target and no gaps are open.
3. Press **Reset**, then choose **Company data centre** under **Lose**. Borrower payments and Regulatory reporting miss their target, because there is no second copy of the loan ledger server.
4. In **Remediation list, highest risk first**, tick the first box. The open gap count drops from 23 to 22 and the row is struck through.
5. Under **Guardrail for Terraform plans**, press **Check plan**. The sample plan is shown as blocked, with 3 violations and what to change for each.

## What it does

| Part | What it does |
|---|---|
| Failure drill | Loses a region, one zone or the data centre and shows, per service, time down and data lost against the limit |
| Remediation list | Each gap with its fix, a risk score, engineer days and the services behind it |
| Guardrail for Terraform plans | Lists rule violations for the resource changes in `terraform show -json` output |
| The standard | The limits for each tier |

The same program also checks a plan from the command line and exits with code 1 when it finds a violation, so a pipeline can stop on it.

## Why it is built this way

- **One table of limits drives the drill and the gap list.** Each tier sets time to recover, data loss, restore testing and whether zones and a second region are required (parts in the data centre get no zone gap). The limit: the plan check does not read this table. It has its own fixed rules.
- **A shared part is held to the strictest tier behind it.** A key vault used by a tier 1 service is judged as a tier 1 key vault. The limit: only the services listed in the sample data count, and a part that no service needs gets no gaps.
- **Gaps are ranked by what depends on them.** The score adds a weight for each dependent service (5, 3 or 1 by tier), times a weight for the kind of gap. Equal scores go to the smaller job first. The limit: the weights are fixed in code.
- **Planning a fix never changes the sample.** The browser sends the ticked fixes with each drill request, and the server applies them to a fresh copy. The limit: a page reload clears your ticks.

![The remediation list ranked by risk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hybrid-recovery-standard-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|POST /api/evaluate| W[Go web server]
  W --> E[estate: limits, gaps, drill]
  B -->|POST /api/plan| W
  W --> P[plancheck: plan rules]
  C[recoverydesk check plan.json] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only, `net/http` |
| Page | HTML and plain JavaScript, built into the program with `embed` |
| Data | A sample estate written in Go; no database |
| Tests | Go tests for the drill, the ranking, a sample plan and the HTTP routes |

## Run it

Needs Go 1.22 or newer.

```bash
go test ./...
go run ./cmd/recoverydesk check examples/plan.json   # ends with exit status 1: the sample breaks rules
go run ./cmd/recoverydesk                            # then open http://localhost:8080
```

`PORT` changes the port.

## Technical details

- **Plan rules:** storage accounts need `ZRS`, `GZRS` or `RAGZRS` replication. `azurerm_mssql_database` needs zone redundancy. Key vaults need purge protection. Kubernetes default node pools need at least two zones listed. `azurerm_virtual_network_gateway` needs active-active. Resources of these five types also need `tier` and `owner` tags.
- **What the plan check skips:** Other resource types are not checked or counted, so a plan made only of them passes.
- **The drill:** a zone redundant part rides out a lost zone. A part that is hit and has a copy elsewhere fails over and loses at most 5 minutes of data. Without a copy, a lost site means no recovery until it returns, and a lost zone means a restore.
- **Data handling:** a pasted plan is sent to the server and checked in memory. The program does not save or log it.
- **Limits:** the web check takes plans up to 1 MB. Times are planning figures, not measurements.
- **Not included:** reading a live Azure subscription, sign-in, saved plans.
