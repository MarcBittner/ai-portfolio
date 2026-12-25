# Deploy Key Retirement

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deploy-key-retirement-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

Release pipelines often sign in to the cloud with a key that was made years ago, never expires
and can do almost anything. This app shows how to replace such a key with a short-lived sign-in,
prove the job still works, and only then delete the key.

**Live demo: [deploy-key-retirement-demo.tanglement.dev](https://deploy-key-retirement-demo.tanglement.dev)**

All names, pipelines and logs are invented. No cloud account is called.

![Three pipelines, the stored keys of one and the narrow role that replaces them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deploy-key-retirement/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Try the old key**. It is accepted from any laptop, 1127 days after it was made.
2. Press **Write least-privilege role**, then **Replay 90 days of calls**. The role came from 30 days of logs, so 7 of 8 calls work: a database snapshot last used 74 days ago would break.
3. Set **Audit log window** to 90 days. Press **Write least-privilege role**, **Replay 90 days of calls** and **Try to break in**. All 8 calls work and 6 of 6 attempts are refused.
4. Press **Delete old key**, then **Try the old key** again. It is refused.
5. Open **Commission statements**, choose 90 days, tick **Trust every repository in the organisation** and press the same three buttons. Other branches and repositories get in, and **Delete old key** stays disabled.

## What it does

| Part of the page | What it does |
|---|---|
| What is stored today | Shows the old key, what it can do, the other secrets and their ages |
| Write the replacement role | Builds a role from the audit log window, with Terraform and a GitHub Actions change |
| Prove it before the key goes | Replays the recorded calls and runs six break-in attempts |
| Delete the old key | Lists what still blocks deletion, then marks the key and secrets as removed |

## Why it is built this way

- **The role comes from what the job called.** It gets the calls seen inside the chosen window, plus reading its moved secrets. The limit: a job run less often than the logs reach back would still be missed, and the logs here are samples.
- **The replay covers the whole log.** It runs the 90 days of recorded calls against the new role, so a short window shows what it would break. The limit: the replay checks the calls against the policy inside this program, not in a cloud.
- **Deletion needs both proofs.** The server marks a key deleted only when the replay has no denied call and no break-in attempt got in. The limit: deleting is simulated.
- **The pipeline proves who it is with a signed token.** The check reads the RS256 signature, then issuer, audience, expiry and subject. The limit: this program issues the tokens itself in place of GitHub.
- **A wide trust rule is caught.** Trusting every repository lets another branch and another team's repository in, and deletion stays blocked. The limit: the attempts are a fixed list of six.

![Break-in attempts against a trust rule that is too wide](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deploy-key-retirement/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| S[Go HTTP server]
  S --> L[Sample audit log]
  L --> R[Role policy]
  R --> P[Replay]
  S --> T[Signed tokens and trust check]
  P --> D[Delete gate]
  T --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library |
| Page | HTML and JavaScript embedded in the binary |
| Tokens | RS256, signed and checked in the program |
| Container | Docker, distroless image |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/deploy-key-retirement
go test ./...
go run .    # then open http://localhost:8080
```

## Technical details

- **Output:** Terraform for AWS (role, trust conditions, policy, Secrets Manager) or for GCP (workload identity pool, custom roles, Secret Manager), plus the workflow change. It is not applied or checked against a provider.
- **Short-lived:** the AWS workflow asks for a 900-second session, while the Terraform role allows up to 3600. The GCP output sets no duration.
- **Trust:** the condition can use `*` as a wildcard.
- **Audit log:** fixed sample data for three pipelines, two on AWS and one on GCP.
- **Privacy:** there is no sign-in. The browser keeps a random id, and each id has its own progress in memory.
- **Limits:** progress is lost on restart. When 500 ids are held, the next new one clears them all. A JSON object longer than 4096 bytes is refused, and an unknown action is rejected. So is an unknown window when planning a key not yet deleted.
- **Tests:** they cover the short-window break, the wildcard trust, refusal to delete without proof, a foreign signature, a wrong audience and the HTTP errors.
