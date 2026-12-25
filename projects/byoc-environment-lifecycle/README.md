# Customer Environment Onboarding

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://byoc-environment-lifecycle.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

Setting up a separate environment for each large customer invites one-off changes. This app
turns discovery call notes into a plan of standard modules, says what must be refused, and
walks the environment from setup to removal.

**Live demo: [byoc-environment-lifecycle.demo.tanglement.ai](https://byoc-environment-lifecycle.demo.tanglement.ai)**

The customers are invented. No cloud account is touched and each apply is simulated.

![A bank's discovery notes turned into a plan of standard modules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/byoc-environment-lifecycle/docs/main.webp)

## Try it

1. The page opens on **A bank: dedicated, in their AWS account**. Under **What was read**, each field shows the sentence it came from. The plan lists nine modules and this customer's variables.
2. Under **Decisions**, private connectivity and audit export are covered by standard options. The weekly cost report is marked as new platform work.
3. Type a name in **Approver** and press **Approve and provision**. The audit table fills with each simulated step.
4. Press **Upgrade (inject a failure)**. The probe fails during the node rollover and the node pool rolls back. Press **Draft the root-cause note (AI)**. **Upgrade** retries cleanly, and **Decommission** asks you to type a word to confirm.
5. Press **A hospital group: the request breaks the rules**. EU patient data in a US region and permanent admin both show as blocked, and provisioning is greyed out.

## Screens

| Screen | What it does |
|---|---|
| Environment | Discovery notes, what was read, decisions, the plan with its commands, a button that drafts a note to the security team, lifecycle buttons, the failed upgrade box with its root-cause button, and the audit table |
| Eval | Scores of the intake rules and blocking findings on labelled notes |

## How the AI is kept honest

- **The plan comes from code, not from a model.** Text rules read the notes and Go code builds the module list, the variables and the blocked items. The model only words two notes. The limit: the rules match wording, not meaning. "Give us a public API endpoint" is not refused, and "We do not need a public endpoint" is blocked.
- **Provisioning needs a ready plan, a name and that plan's hash.** An empty name or one of spaces, a wrong hash or a plan with blocked items is rejected by the server. The limit: the name is free text and nobody's identity is checked.
- **The rollback does not pretend to downgrade the cluster.** After the injected failure the node pool stays on the old Kubernetes version while the control plane stays one minor ahead. The limit: the failure and its cause are scripted.

![A failed upgrade rolled back, with the root-cause note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/byoc-environment-lifecycle/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Go HTTP server]
  S --> I[Intake rules and plan builder]
  S --> L[Simulated lifecycle and audit log]
  S --> E[Eval on labelled notes]
  S -.optional.-> G[Chat-completions gateway]
  G -.-> V[Number check or template]
```

## Stack

| Layer | Choice |
|---|---|
| App | Go 1.22, standard library |
| Page | One HTML file with an inline script, embedded in the binary |
| AI | A chat-completions gateway if you set one, for the two notes |
| Data | In memory |
| Tests | Go tests, plus the labelled notes in `internal/eval` |
| Container | Docker, distroless image |

## Run it

Needs Go 1.22 or newer, and a C compiler for the race detector.

```bash
cd projects/byoc-environment-lifecycle
go test -race ./...
go run ./cmd/envctl eval
echo "BYOC on AWS in us-east-1, 900 rps." | go run ./cmd/envctl plan
go run ./cmd/envctl   # then open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a gateway to get model-written notes. The request names no model.

## Technical details

- **Intake** (`internal/env/spec.go`): reads cloud, deployment model, region, residency, compliance, Kubernetes version, peak load and GPU need. It refuses three requests, in the wordings it knows: a public endpoint, standing admin access and turning audit logs off.
- **Plan** (`internal/env/plan.go`): blocks include missing answers, a region on the wrong cloud and customer keys for PCI or HIPAA data on a shared tenant. The hash covers the spec and modules.
- **Lifecycle** (`internal/fleet`): provision, upgrade by one minor version, rollback and decommission. Only dedicated deployments upgrade. Each later audit entry's short hash includes the one before it, but nothing verifies the chain.
- **Privacy:** what you paste stays in memory. A request for a model note sends facts about the plan or the failed upgrade to the gateway, which can include sentences quoted from your notes, plus a visitor id taken from your address or the forwarding header.
- **Limits:** a notes request whose JSON runs past 8 KB is rejected, and the oldest environment is dropped after 300. No login.
- **Eval:** twelve labelled notes written alongside the rules, so it catches regressions only.
- **Not included:** Terraform, Helm or cloud calls.
