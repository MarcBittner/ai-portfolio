# Access Change PR Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://access-change-pr-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A small change to a config file can hand someone far more access than they need. This app
checks such changes before they are merged, blocks the risky ones and offers short grants,
with an approval step, in place of standing access.

**Live demo: [access-change-pr-gate.demo.tanglement.ai](https://access-change-pr-gate.demo.tanglement.ai)**

The pull requests, names and accounts are invented.

![A blocked pull request with findings under each file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/access-change-pr-gate/docs/main.webp)

## Try it

1. The page opens on pull request #101 with the verdict "BLOCKED: cannot merge". Read the findings under each file.
2. Press **Ask the model for a least-privilege fix**. The answer is marked accepted, rejected or no proposal. It can take a minute or more.
3. Press **#102 Add export worker (least privilege)**, which passes. Then press **#103 GCP, Azure and Crossplane access**, which is blocked.
4. Under the pod text box, press **Send to admission webhook**. The reply refuses the privileged pod.
5. Press **Read logs, 2 hours**, **Request access**, then **Approve as the requester**, which is refused. **Approve as on-call lead** makes the grant active and shows its manifest.

## What it does

It is a single page with these parts:

| Part | What it shows |
|---|---|
| Review a pull request | The verdict, the files, their findings and any fix buttons |
| Admission webhook | A pod you can edit and the reply from `/admit` |
| Just-in-time access | The request, its grant, approval buttons and audit log |
| Regression gate | How many labelled cases pass in each class, and the gate result |

The same rules run from the command line: start `./run.sh` with `lint` and a folder. It reads
`.tf`, `.yaml` and `.yml` files, prints GitHub Actions annotations, and exits non-zero to block.
A "review" verdict exits 0.

## How the AI is kept honest

- **Fixed rules give the verdict, not the model.** Critical and high findings block, medium ones ask for review. Limit: the rules look for listed patterns, so a risk they do not know passes.
- **A model fix is rechecked before it is marked accepted.** The same rules run on the proposal. Limit: contents can be cut, so the workload may break.
- **The admission webhook applies the same object rules.** `/admit` checks one Kubernetes object sent for admission. Limit: it does not scan for secrets, and a cluster role binding to an unlisted role passes there.
- **Some unreadable AWS IAM policies are blocked.** This covers a `policy` or `assume_role_policy` on a Terraform `aws_iam_` resource that the gate cannot work out, such as one using a variable. Limit: inline policy blocks and data sources are not read.
- **A grant is short and needs an approval step.** Code limits the namespace, resources and verbs, caps it at eight hours, and refuses an approver whose name matches the requester's. Limit: names are typed, not logged in, so a changed name passes.

![A plain-English request turned into an approved grant](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/access-change-pr-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser or CI] --> H[Go HTTP server and lint command]
  H --> R[Policy rules]
  H --> J[Access desk: limits, approval, log]
  H --> F[Fix check]
  F --> R
  F -->|description, findings, file| M[Model gateway, optional]
  J -->|request text| M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library HTTP |
| Parsers | `github.com/hashicorp/hcl/v2` and `gopkg.in/yaml.v3` |
| Page | static HTML, one stylesheet and one script |
| Data | in memory |
| Model | gateway answering `/v1/chat/completions` without a key |
| Tests | Go tests and an eval command |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/access-change-pr-gate
go test ./...
./run.sh eval     # exits 1 if a labelled case fails
./run.sh          # port 8080 unless PORT is set
```

Set `LLM_GATEWAY_URL` to turn on the model.

## Technical details

- **Rules:** AWS IAM in Terraform and Crossplane, some GCP and Azure access, Kubernetes role and binding risks, risky pod settings and a few patterns for secrets written in plain text.
- **Access requests:** the namespaces are `payments`, `ingest`, `query` and `observability`. Code refuses requests containing words such as secrets or forever. Write verbs are removed unless the text has a word such as exec, restart or delete, matched anywhere inside a word.
- **Without a model:** access requests are read by keywords and labelled so, and no fix is proposed.
- **Model calls:** the description, file and findings, or the request text, plus a visitor id from the forwarded-for header or network address, go to the gateway.
- **Audit log:** each later entry carries a hash of the one before. It is held in memory, keeps the newest 200 entries, and nothing checks the chain.
- **Limits:** Terraform is read without a plan. The evaluation cases were written with the rules, so they catch regressions and do not measure coverage.
- **Not included:** sign-in, a database, or a controller that applies or removes grants.
