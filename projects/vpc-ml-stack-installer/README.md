# Model serving stack installer

[![Live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://vpc-ml-stack-installer.demo.tanglement.ai)
[![Projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A customer wants to run AI models inside their own cloud account. This app checks the account against a set of rules, shows what would be built, waits for a named approval and then installs it. Buttons simulate drift from the approved plan, and a controller puts it back.

**Live demo: [vpc-ml-stack-installer.demo.tanglement.ai](https://vpc-ml-stack-installer.demo.tanglement.ai)**

The accounts are invented, the install is simulated and no cloud is touched.

![Policy checks failing on a fresh account](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vpc-ml-stack-installer/docs/main.webp)

## Try it

1. The page opens on a fresh account and says 7 of 7 checks fail. Each row gives the fix and who has to make it.
2. Press **Apply every fix and check again**. All checks pass. Press **Approve and install**. The health report shows 11 of 11 resources ready.
3. Press **Turn off mutual TLS**, then **Run the controller**. The report turns degraded, then healthy again.
4. Press **Lose a GPU node**. One model drops to 1 of 2 replicas. Press **Run the controller** again.
5. Press **Write the note to the customer**, then **Run the eval**. The line under the note starts with "Written by", and the eval shows 24 of 24 cases pass.

## What it does

| Part | What it shows |
|---|---|
| Check the account | Seven rules: zones, outbound route, GPU quota, permissions, key, public endpoint and mesh encryption |
| Review the plan | Resources in four layers: compute, ML components, integrations and model services |
| Health report | Resource state, GPUs in use, buttons that break things and an event log |
| Note to the customer | A short note from a model or from a template |
| Eval | Breaks the passing sample one way at a time |

## How the AI is kept honest

- **Code decides and the model only words the note.** Checks, plan and health come from Go code. Without a gateway a template writes the note.
- **The note's digits are checked against the facts.** A reply with a plain number such as 777 that the facts lack is replaced by the template. Numbers written as words, mixed-up figures and wrong wording are not caught.
- **Event tags are checked.** A square-bracket tag such as E999 that appears nowhere in the facts rejects the reply. Other ways of naming an event are not checked as tags.
- **Install needs a passing account.** It also needs an approver name and the plan hash from the check. The name box is prefilled, and the name is not verified.
- **The controller repairs the two hand edits and the lost node.** These are simulated faults started by buttons. It does not read a real cloud or cluster.

![The health report after a lost GPU node](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vpc-ml-stack-installer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] --> API[Go HTTP server]
  API --> Checks[Policy checks and plan]
  API --> Controller[Controller on a simulated cluster]
  API --> Note[Note and number check]
  Note --> Gateway[Optional model gateway]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go 1.22 standard library |
| Page | One embedded HTML file |
| Model | The one behind `LLM_GATEWAY_URL` |
| State | In memory |

## Run it

You need Go 1.22 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/vpc-ml-stack-installer
go test ./...
go run . eval
go run .
```

Then open http://localhost:8080.

## Technical details

- **Account document:** you can edit it under **Account document**. An unknown field inside the document is refused. It must name the cloud `aws` and list 1 to 6 models.
- **Permission rule:** it fails `*`, `iam:*` and actions ending in `:*`. A wildcard inside an action name passes.
- **Privacy:** with a gateway set, the note request sends the customer name, health, counts, open problems and the last 6 events. An `x-visitor-id` header carries the first `X-Forwarded-For` value, or the connection address.
- **Plan only:** the Terraform, Helm and `InferenceService` entries are descriptions. Nothing is applied.
- **Installs:** the server keeps the newest 300 in memory.
- **Not included:** sign-in, a database, a real cluster or a cloud account.
