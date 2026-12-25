# Blast Radius Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://blast-radius-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Open Policy Agent](https://img.shields.io/badge/Open%20Policy%20Agent-0.68-7D9199?logo=openpolicyagent&logoColor=white)](https://www.openpolicyagent.org/)

If someone steals one machine identity, what can they reach, and did this change make that
worse? This app reads a planned cloud change, shows new paths to the most sensitive things
and returns a verdict: pass, block or pass with exceptions.

**Live demo: [blast-radius-gate-demo.tanglement.dev](https://blast-radius-gate-demo.tanglement.dev)**

The accounts and names are invented.

![A blocked change showing what an identity would newly reach](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/blast-radius-gate/docs/main.webp)

## Try it

1. The page opens on **#318 Let the release job run a smoke test**. The verdict is "BLOCKED: do not merge", and the release job gains the signing key and three other targets.
2. Press **Apply the paved-road fix**. The verdict becomes "PASS: safe to merge".
3. Open **#321 Let GCP analytics read the feed archive**. Under **New paths to crown jewels**, one path starts at any Google account on the internet.
4. Open **#327 Debug the node cluster from home**. Fill in **Owner** and a **Reason** of 10 or more characters, then press **Request exception** once for each of the two findings. The verdict becomes "PASS WITH EXCEPTIONS".
5. Press **Download SOC 2 evidence** to save the result as JSON.

## What it does

| Part of the page | What it shows |
|---|---|
| Blast radius by identity | What entry identities in the new plan reach, before and after |
| New paths to crown jewels | One route for each newly reached target |
| Policy findings (OPA) | Severity, control labels, status and the exception form |
| Terraform in this pull request | Code for the sample changes, and the policy file |
| Check your own plan | A box for the JSON output of a Terraform plan |

## Why it is built this way

- **Reach is compared before and after.** The same path walk runs over the earlier state and the planned one. Limit: a pasted plan with no earlier state is not compared.
- **The gate reads the plan, not the source.** It works from the values in the plan JSON. Limit: it handles a short list of resource types, and others pass without a warning.
- **Some unreadable policies block the merge.** A role trust policy or an `aws_iam_role_policy` that is only known after apply is a critical finding. Limit: inline policy blocks and `aws_iam_policy` in that state are not reported.
- **Rules are written in Rego.** Open Policy Agent turns the plan and the new paths into findings and a verdict. Limit: the path walk itself is Go code.
- **An exception needs an owner, a reason and a number of days.** The reason has at least 10 characters and the days run from 1 to 30. Critical findings cannot be waived. Limit: the owner is typed text, and nothing is stored or expires.

![New paths that cross from one cloud to another](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/blast-radius-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go HTTP server]
  S --> P[Plan reader]
  P --> R[Reach graph, before and after]
  P --> O[Rego policy in Open Policy Agent]
  R --> O
  O --> V[Verdict and findings]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library HTTP |
| Policy | `github.com/open-policy-agent/opa` |
| Page | one embedded HTML file with inline scripts |
| Data | sample plans built into the program |
| Model | none |
| Tests | Go tests |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/blast-radius-gate
go test ./...
go run ./cmd/blastgate     # port 8080 unless PORT is set
```

`scripts/plan.sh` rebuilds the sample plans. It needs Terraform and Python.

## Technical details

- **Paths include:** role trust, `aws_iam_role_policy` allows, `sts:AssumeRole`, an AdministratorAccess attachment, some permission-editing actions by a role on itself, some Google grants and a Google identity named in a role's `gcp_identity` tag.
- **Targets:** AWS secrets, the state file in buckets and Google secrets, where tagged `crown_jewel` as `true`, and KMS aliases. A grant written another way can be missed.
- **Your own plan:** paths assume the sample account number, region and Google project, so results for another account are not reliable.
- **Data:** a pasted plan is checked in memory and not stored. Do not paste anything secret.
- **Not read:** inline policy blocks, statements that exclude resources, resource policies, service control policies, permission boundaries and managed policies listed on a role itself. Conditions are ignored apart from the trust policy `:sub` check, so a conditional deny can hide a path.
- **Not included:** sign-in and stored history.
