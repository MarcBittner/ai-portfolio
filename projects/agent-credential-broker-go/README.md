# Agent Credential Broker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-credential-broker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A team wants an AI agent to work in its systems without giving it the real password or API
key. Here the agent gets a short pass that allows a few things. A broker checks each call
and adds the real secret itself.

**Live demo: [agent-credential-broker-demo.tanglement.dev](https://agent-credential-broker-demo.tanglement.dev)**

The people, tickets and deploys are invented.

![The broker page with access, failure controls and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-credential-broker-go/docs/main.webp)

## Try it

All visitors share one server, so press **Reset** first.

1. Press **Agent asks for ticket access**, **Read tickets**, then **Reply (safe to retry)** twice. The second reply is answered from the first result, and upstream writes stays at 1.
2. Press **Read payroll**, then **Deploy**. Both are refused with status 403, and the reason names the missing rule or scope.
3. Press **On behalf of dana (support)**. Then press **On behalf of sam (release manager)** and **Deploy**. It succeeds, and the audit log shows sam as the subject and the agent as the actor.
4. Press **Reset**, **Agent asks for ticket access**, **Slow or restore upstream**, then **Send 12 reads**. All three circuit breakers open and the error budget is spent.
5. Press **Reset**, **Agent asks for ticket access**, **Skip 6 minutes**, then **Read tickets**. The token has expired.

## What it does

| Part of the page | What it shows |
|---|---|
| Get access | Buttons that ask for a token, alone or on behalf of a person |
| Use it | Calls through the broker and the answer to each |
| Break it | Slow upstream, 12 reads, stopped node, revoke, key rotation, clock skip, reset and the error budget |
| Audit log | The latest broker calls with status and reason |
| Policy | The three rules |

## Why it is built this way

- **A call is denied unless a rule allows it.** The call needs a matching rule and the scope, and a deploy also needs a person in the release group. Limit: the three rules are fixed in code, and encoded dot segments in a path are not resolved first.
- **The upstream secret stays in the broker.** The server makes it up at start and at reset, and sends it upstream itself. Limit: the agent holds its own client secret, a demo value shown in the page's source.
- **Nodes check tokens with their own copy of the public keys.** A node asks for a key when it meets an unknown key name, so revocation is the shared check. Limit: a token may fail after two key rotations.
- **A policy refusal does not count as a failure.** Only server errors lower availability against the 99% target. Limit: refused calls still count in the total.
- **A slow upstream opens a circuit breaker.** Limit: each node counts alone, and **Skip 6 minutes** ends the wait early.

![The audit log with allowed and refused calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-credential-broker-go/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Browser acting as the agent] --> T[Token endpoint]
  A --> N[Broker node: check token, policy, repeat key, breaker]
  T --> K[Signing keys]
  N --> K
  N -->|upstream secret| U[Simulated upstream]
  N --> L[Audit log and metrics]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Tokens | RS256 JWT, OAuth 2.0 client credentials and token exchange |
| Page | one embedded HTML file with an inline script |
| Data | in memory |
| Model | none |
| Tests | Go tests |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/agent-credential-broker-go
go test ./...
go run .          # port 8080 unless PORT is set
```

`ISSUER` sets the issuer name written into tokens.

## Technical details

- **Lifetimes:** an access token lasts five minutes and the sign-in token ten.
- **Endpoints:** among them OIDC discovery, JWKS, `/oauth/token`, `/proxy/`, and `/metrics` in Prometheus text format.
- **Who can do what:** the sign-in step has no password, and the slow, stop, rotate, skip and reset controls are open to anyone.
- **Simulated:** the three nodes, the identity provider and the upstream run in one process. State is lost on restart.
- **Not included:** a real identity provider, a secret vault, a database.
