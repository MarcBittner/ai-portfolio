# Release trust board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-trust-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A software team serves utilities, tower operators and fiber builders. A bad release can leave
crews without work orders, or an outage ticket without a crew. This board answers one question
for each release: can it go out? It looks at the uptime budget, at what is in the build and at
what the AI agent is allowed to do, and names the customers affected.

**Live demo: [release-trust-board-demo.tanglement.dev](https://release-trust-board-demo.tanglement.dev)**

All services, customers, releases and vulnerability numbers are invented.

![The release board with one decision for each release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-trust-board/docs/main.webp)

## Try it

1. Press "Site and asset register 8.3.0". It is on hold: it was built on a laptop and carries a critical vulnerability 12 days past its fix deadline.
2. Press **Rebuild on the trusted builder**, wait for the finding to go, then press "Upgrade to 2.3.4". The decision turns to Ship.
3. Press **Change the file after it was built**. The release is held again, and the new finding offers no exception.
4. Press "AI site assistant 1.9.0", then **Pin to the reviewed version**, **Require human approval** and **Issue a 1 day token**, one at a time. The decision turns to Ship.
5. Press "Outage dispatch API 2.7.0". Under **Feature releases are frozen for this service**, fill **Approver** and **Reason** (10 characters or more) and press **Record exception**. The decision becomes Small group first.

## What it does

One page with these parts.

| Part | What it shows |
|---|---|
| Release table | Four releases, each with uptime budget, supply chain, AI agent and decision |
| Who is affected | The promise made for the service and the kinds of customers that depend on it |
| Error budget | Bad minutes used in the last 30 days and the burn rate of the last hour |
| Findings | What blocks or slows the release, with a button for a fix where there is one |
| Release record | A text summary of the decision, the source commit, the file digest and the findings |

The decision is one of Ship, Small group first or Hold.

## Why it is built this way

- **A spent error budget holds a feature release.** A reliability fix may go to a small group instead, and so may a release with under a quarter of the budget left. Limit: the app takes the sender's word that a change is a reliability fix.
- **A failed build check has no exception.** The signature, the file digest and the builder are checked on each evaluation. Limit: the app signs its sample build and checks it in the same request, so this shows the rule, not a real build chain.
- **A changed tool description is noticed by its fingerprint.** Tool names, descriptions and the write flag are hashed and compared with the reviewed version. Limit: whether a tool needs approval is not part of the hash.
- **An exception needs a name, a reason and 1 to 30 days.** The finding then counts as small group first, and the record prints an end date. Limit: nothing stores the exception, so the date is counted from the day of the check and nothing enforces it.

![A held release with its findings and record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-trust-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|fixes and exceptions| S[Go HTTP server]
  S --> E[trust: evaluate]
  E --> P[sign and verify the build]
  E --> D[(sample data in code)]
  E -->|findings and record| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library only, one binary with the page inside |
| Signing | Ed25519 signatures and file digests from the Go standard library |
| Screen | HTML, CSS and a short script |
| Tests | Go tests for the decisions and the HTTP routes |

## Run it

Needs Go 1.22 or newer. Run from this folder.

```bash
go test ./...
go run ./cmd/trustboard   # http://localhost:8080
```

## Technical details

- **Rules:** a critical vulnerability has 7 days to be fixed, a high one 30 and a medium one 90. Past that the release is held, and before it the release goes to a small group.
- **Secrets:** the release is held when a listed secret lives longer than one day.
- **State:** the server keeps none. The page sends the fixes and exceptions with each request, so a reload starts over.
- **Signing key:** a new one is made at each start.
- **API:** `GET /api/releases`, `POST /api/evaluate` and `GET /health`.
- **Privacy:** there is no sign-in, and no audit log is stored.
- **Not included:** a real build system, package scanner or tool server.
- **No AI model** is called. The AI assistant in the sample data is a release being judged.
