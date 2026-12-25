# Multicloud Guardrail Adoption

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multicloud-guardrail-adoption-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Terraform](https://img.shields.io/badge/Terraform_HCL-844FBA?logo=terraform&logoColor=white)](https://github.com/hashicorp/hcl)
[![OPA](https://img.shields.io/badge/OPA_Rego-7D9199?logo=openpolicyagent&logoColor=white)](https://www.openpolicyagent.org/)

A security team writes one set of rules for several clouds, but each product team builds its own way.
This app checks the files of four teams against the same nine rules, shows who meets them,
and gives each team a version that does. It also checks new changes and grants short-lived access.

**Live demo: [multicloud-guardrail-adoption-demo.tanglement.dev](https://multicloud-guardrail-adoption-demo.tanglement.dev)**

All data is invented; no cloud account is connected.

![The table of nine controls and four teams, with passes and failures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-guardrail-adoption/docs/main.webp)

## Try it

1. Under **Adoption by team**, 14 of 32 checks pass at the start.
2. In the row `No standing admin`, choose the failing cell for Engine build. You see the finding and a corrected file. Press "Move Engine build to the paved road". Now 19 of 32 pass.
3. Under **Check a change before it merges**, press **Risky Terraform**, then **Check change**. It is blocked with two findings. Press **Risky deployment**, then **Send to admission webhook**. The cluster rejects it.
4. Under **Workload identity and just-in-time access**, choose the identity `bidder`, the scope `admin` and the approver `dana`, then press **Request certificate**. It is refused, because dana owns that identity. With `priya` it is issued.
5. Press **Use it now**: accepted. Press **Use it in 2 hours**: rejected, because the certificate has expired.

## What it does

| Part | What it does |
|---|---|
| Adoption table | Runs nine controls on the files of four teams on AWS, Azure and Google Cloud |
| Exceptions | Accepts a gap for 1 to 90 days, with an approver and a reason, and counts it apart from a pass |
| Merge check | Judges Terraform or Kubernetes text before it is merged |
| Admission webhook | Answers a Kubernetes cluster's question whether a deployment may start |
| Just-in-time access | Issues a certificate that expires, with admin access limited to 15 minutes |
| Audit evidence | Downloads results, exceptions on failing cells, access list and event log |

## Why it is built this way

- **One policy file decides in three places.** The table, the merge check and the admission webhook run the same Rego rules. Limit: two of the nine rules need the whole cluster, so they run only in the table.
- **A signature belongs to one exact image.** The webhook checks a signature over the image name with its digest, so in a named Deployment with named containers, a changed digest is rejected. Limit: the container rules read only the main containers of a Deployment. A privileged Pod, StatefulSet, init container or unnamed Deployment is let through.
- **Admin access needs an approver other than the owner.** The owner of an identity cannot approve admin for it, and an AI agent is refused admin. Limit: no sign-in; the approver is picked from a list.
- **An exception is not a pass.** It has its own label and its own count, can only cover a failing cell, and ends on a date. Limit: an approver may be from the same team as the gap.
- **Each log entry's hash covers the entry before it.** A changed entry stops fitting if the one before it is still kept. Limit: the app does not check the chain itself, and whoever controls the server could rewrite it whole.

![The admission webhook rejecting a deployment with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-guardrail-adoption/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Team files: Terraform and Kubernetes] --> P[Parser]
  C[Pasted change] --> P
  K[Cluster admission request] --> P
  P --> R[Rego policy]
  S[Signed image list] --> R
  R --> A[Adoption table]
  R --> M[Merge or admission answer]
  I[Access request] --> D[Access rules]
  D --> CA[Certificate authority]
  A --> L[Audit evidence]
  CA --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22 |
| Policy | Rego, run by the embedded OPA library |
| Terraform reader | HashiCorp HCL parser |
| Certificates | Go `crypto/x509` with Ed25519 keys and SPIFFE names |
| Page | One HTML file with plain script, embedded in the binary |
| Tests | Go `testing` and `httptest` |

## Run it

Needs Go 1.22 or later.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/multicloud-guardrail-adoption
go test ./...
PORT=8080 go run .   # then open http://localhost:8080
```

## Technical details

- **Rules:** `engine/policy/standard.rego`, also shown by **Read the policy (Rego)**. Team files: `estate/`.
- **Terraform:** only `resource` blocks are read. Modules are not opened and variables are not filled in. A port opened by a separate AWS security group rule resource is not noticed.
- **Secrets:** in a named Deployment's main containers, a plain-text secret is found by the variable's name, one with KEY, TOKEN, SECRET or PASSWORD in capitals. Other names are missed.
- **Access:** read lasts up to 60 minutes, deploy up to 30. The certificate authority is made at server start.
- **Limits:** where a request body is read, a JSON value over 64 KB is refused. The app keeps the last 200 log entries and the last 20 certificates.
- **Data:** in memory, shared by visitors. **Reset sample data** restores it.
- **Tests:** corrected teams pass each control, each control catches something, a signature does not fit another digest, and some exception, webhook and access rules hold.
- **Not included:** a real cluster, storage and sign-in.
