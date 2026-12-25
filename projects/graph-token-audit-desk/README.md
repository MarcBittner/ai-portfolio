# Graph Token Audit Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://graph-token-audit-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.26](https://img.shields.io/badge/Go-1.26-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A team that hands out access tokens for its API needs each token to open one graph variant, and a
record of who asked for what. This app issues and checks such tokens, attacks its own check, lists
problems in a proposed grant, and keeps a chained log of requests.

**Live demo: [graph-token-audit-desk.demo.tanglement.ai](https://graph-token-audit-desk.demo.tanglement.ai)**

The names, variants and grants are invented. The tokens are real-time room tokens, and a room
stands for a graph variant.

![A minted token, its check and the breaker results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/graph-token-audit-desk/docs/main.webp)

## Try it

1. Press **Mint token** with the values already filled in. A publisher token for room-alpha appears with what it allows.
2. Press **Verify**, which allows it. Then press **verify against a DIFFERENT room**, which denies it for room-beta.
3. Press **Run breaker suite**. It reports 8 of 8 attacks blocked.
4. Press **Lint grant** with the values already filled in: a listener grant with no room and a day to live scores 100 for risk.
5. Press **Refresh audit log**, then **Tamper with a record (in a copy)**. The app tries an edit on one record in a copy of the log and shows a notice about the result.

## What it does

| Part | What it does |
|---|---|
| Mint a scoped token | Signs a token for a role, a room, an identity and a lifetime |
| Verify a token | Checks the signature, the room you name and one permission, and refuses a token more than a minute past its expiry |
| Adversarial breaker suite | Runs 8 forged, expired or misused tokens against the check |
| Grant-risk linter | Scores a proposed grant against fixed rules and lists what they found |
| Audit log | Shows recent entries and whether the chain holds |
| Threat model | A fixed table of threats and controls |

## How the AI is kept honest

- **Fixed rules give the findings and the score.** A model only writes the explanation under them. That text is not compared with the findings, so it can be wrong.
- **The page still explains a grant with no model.** With no provider key and no local Ollama, a summary is built from the findings.
- **A caller can supply the explanation text.** The page does this after calling an Ollama on your own machine. The server labels supplied text as coming from there, without checking.
- **The model plays no part in minting or checking tokens.** Those use a signature library and fixed role templates. A check with the room field blank skips the room test.

![The linter findings and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/graph-token-audit-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Go HTTP server]
  B -. optional .-> O[Local Ollama]
  A --> T[Token mint and verify]
  A --> L[Grant rules]
  L -. explanation .-> M[Anthropic, OpenAI, Ollama or OpenRouter]
  A --> H[Hash chained log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.26 |
| Tokens | `livekit/protocol` auth package, HS256 |
| Log | `crypto/sha256` chain, in memory |
| Explanation | Anthropic, OpenAI, Ollama or OpenRouter, each optional |
| Page | One HTML file with a script |

## Run it

Needs Go 1.26. No database or key is required.

```bash
go test ./...
go run ./cmd/relaytoken
```

Then open http://localhost:8080, or the port you set in `PORT`.

## Technical details

- **Signing key:** the default key is in the source, so anyone can forge tokens for a default setup. Set `RELAYTOKEN_API_SECRET` for any real use. The breaker suite always uses the demo key.
- **Roles:** subscriber, publisher and admin. A lifetime left empty is 1 hour, a request for one second is issued as 1 minute, and 13 hours becomes 12. Absurdly large numbers can fall back to 1 hour.
- **Log:** kept in memory, up to 200 entries, and lost on restart. Mint and verify requests that the server can read are added to it. Someone able to rewrite it could recompute the hashes.
- **Models:** the server picks a provider by `LLM_MODE`. The routing setting on the page changes the browser's own Ollama call.
- **Privacy:** there is no sign-in. An identity you type to mint, and the room you mint with or verify, are shown to other visitors in the shared log. A linted grant may be sent to a model provider.
- **Tests:** token checks, the grant rules, the log chain, the breaker suite, routing mode selection and the offline fallback.
- **Not included:** storage, sign-in, rate limits and token revocation.
