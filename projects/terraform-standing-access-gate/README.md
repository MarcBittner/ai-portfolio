# Terraform standing access gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-standing-access-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A cloud change can quietly give one person access that never ends. This app reads the
change before it is merged, blocks the common forms of permanent access, and writes a
short-lived grant to use instead.

**Live demo: [terraform-standing-access-gate.demo.tanglement.ai](https://terraform-standing-access-gate.demo.tanglement.ai)**

All names, accounts and pull requests are invented.

![A blocked pull request with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-standing-access-gate/docs/main.webp)

## Try it

1. The page opens on pull request #214, blocked: one person gets a broad managed policy and a long-lived access key to read some logs.
2. Press **Suggest a just-in-time grant**. You get Terraform for a role limited to those logs, assumed with MFA, ending after the time asked. The gate checks it too.
3. Press "Approve as dana (the requester)" and it is turned down. Press **Approve as the on-call lead** and the grant becomes active.
4. Press **Try an over-broad ask**. It is refused.
5. Press **#215 On-call break-glass role** to see long sessions, no MFA and wide permissions blocked. Then try **Run the gate**.

## What it does

| Part | What it does |
|---|---|
| The pull request | Three sample changes with a verdict and any findings |
| Suggested instead: a just-in-time grant | Turns a stated need into a role, takes approval or denial, allows revoking and shows the audit lines |
| Check your own Terraform | Runs the gate on text you paste |
| Kubernetes admission | Posts a pod to `/admit` and shows allow or deny, without the credential check |
| Policy tests | Scores labelled cases written alongside the rules |

## How the AI is kept honest

- **The model has no say in a verdict.** Lint and admission are rules in code. The limit: they see only what they were written for.
- **The grant comes from a fixed list.** Actions and resources belong to four tasks and three services, and the request text must contain the service name and a task word. The match is on letters, so part of a longer word can count. The length is capped at four hours. The model's reading of the length is not checked against your words.
- **Some asks are refused.** Words such as admin, full access, forever or access key in the request refuse it, whatever the model says. Other wordings can get past this list, but still receive only a listed grant.
- **The requester cannot approve.** An approval sent under the requester's name is turned down, and the written Terraform must pass the gate. No name is checked against a sign-in.
- **It works without the model.** If the model is off or unreadable, or its reading is refused where a keyword reading passes, a keyword parser is used and the page says so. A wrong reading that passes the limits is kept.

Both the trust policy and the permission policy carry a `DateLessThan` condition on the expiry time. Nothing is applied to AWS here, so this was not tried there.

![An over-broad request being refused with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-standing-access-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server]
  CI[Command line in CI] --> R[Rules]
  S --> R
  S --> G[Grant desk in memory]
  G -->|optional| M[Chat completions endpoint]
  G --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server and command line | Go |
| Terraform reader | HashiCorp HCL parser |
| Manifest reader | `gopkg.in/yaml.v3` |
| Page | HTML, CSS and a plain script |
| AI | An optional chat completions endpoint |
| Data | In memory, no database |

## Run it

Needs Go 1.22 or later.

```bash
go test ./...
./run.sh eval                                      # labelled cases
./run.sh lint internal/samples/data/standing       # exits 1: blocked
./run.sh                                           # http://localhost:8080
```

`lint` reads `.tf`, `.yaml` and `.yml` files and prints GitHub Actions annotations. It fails for a blocked change and when it finds no file of those types.

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions endpoint that needs no API key and no model name. The app adds `/v1/chat/completions`.

## Technical details

| Rules | Catch |
|---|---|
| STAND001 to STAND006 | user and group policy resources, access keys, account assignments, two broad managed policies set by `policy_arn`, a role's `max_session_duration` over one hour, a user assuming a role without MFA |
| IAM001 to IAM005 | checks on policy documents of `aws_iam_` resources |
| GCP and Azure | a few role and key checks |
| RBAC, POD and SEC001 | Kubernetes roles and pods, and plain-text credentials |

- **Privacy:** a model request carries the typed need and, in an `x-visitor-id` header, the visitor's forwarded or connecting address. Grants are shared by all visitors.
- **Limits:** the Terraform access rules read `resource` blocks with no plan. Inline policy blocks are not checked, and a value built from a variable may be missed. A medium finding asks for review and `lint` still exits 0.
- **Audit:** each line after the first carries the hash of the one before. The app has no step that verifies the chain.
- **Not included:** applying Terraform and saved state.
