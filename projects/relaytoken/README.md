# relaytoken

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://relaytoken.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![LiveKit protocol](https://img.shields.io/badge/LiveKit-protocol-1f6feb)](https://github.com/livekit/protocol)

A video or voice room needs to know who may come in and what they may do there. If a pass
opens too much, a listener can speak, or a guest can remove people. This app issues passes
limited to one room, checks them, attacks its own checks and warns about passes that allow
too much.

**Live demo: [relaytoken.demo.tanglement.ai](https://relaytoken.demo.tanglement.ai)**

All rooms, people and keys are invented.

![A minted room token with what it allows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/relaytoken/docs/main.webp)

## Try it

1. Under "Mint a scoped token", press **Mint token**. You see the token and what it allows: publisher rights in room-alpha for one hour.
2. Under "Verify a token", press **Verify**, which answers ALLOW. Then press **verify against a DIFFERENT room**, which answers DENY.
3. Press **Run breaker suite**. The table reports 8/8 blocked and says why for each attack.
4. Press **Lint grant** with the fields as they are: a listener, no room, publishing allowed, 24 hours. The risk score is 100.

## What it does

One page with five parts.

| Part | What it does |
|---|---|
| Mint a scoped token | Turns a role, a room, a name and a lifetime into a signed token |
| Verify a token | Checks a token against a room and a permission |
| Adversarial breaker suite | Runs prepared attacks on the token checks and lists the results |
| Grant-risk linter | Scores a proposed set of permissions and explains the findings |
| Threat model | Eight threats to real-time rooms, each with a mitigation and a control |

The token is a signed JWT in the format of the LiveKit protocol library. The three roles are
subscriber (listen only), publisher (speak and listen) and admin (also manage the room).

## How the AI is kept honest

- **The rules decide the findings and the score.** Plain code works them out from the proposed permissions, and a model is only asked to write the explanation. Limit: the explanation text is not checked, and a caller can send their own in place of it.
- **A token is checked for more than its signature.** Verify also checks expiry, the room and the permission asked for. Limit: the room is checked only when one is named, a token with no expiry passes, and an expired token is still accepted for about a minute.
- **Minting takes a role, not a list of permissions.** The lifetime is held between one minute and 12 hours, and is one hour when none is given. Limit: minting needs no sign-in, so whoever reaches the service can ask for an admin token.
- **The attacks run against the real verify function.** Forged, edited, expired and wrong-room tokens are among the eight. Limit: the suite signs with the built-in demo key, not the key the server was started with.

![The breaker suite results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/relaytoken/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go HTTP server]
  S --> T[token: mint and verify]
  S --> A[adversary: attack suite]
  A --> T
  S --> G[grant: rules]
  G -->|explanation only| L[llm: model or fixed text]
  S --> M[threatmodel]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library HTTP server, with the page compiled into the binary |
| Tokens | `github.com/livekit/protocol` auth package, HS256 |
| Explanation | Anthropic, OpenAI, Ollama or OpenRouter when set up, otherwise fixed text |
| Tests | Go tests for the token, grant, attack and model packages |

## Run it

Needs Go 1.26. Run from this folder. No key or model is needed.

```bash
./run.sh test
./run.sh demo    # walks through mint, verify, attacks and lint in the terminal
./run.sh run     # http://localhost:8080
```

## Technical details

- **Keys:** `RELAYTOKEN_API_KEY` and `RELAYTOKEN_API_SECRET` set the signing pair. Without them the service uses a demo secret that is written in this public source, so anyone can sign a token it accepts.
- **Issuer:** verify does not compare the token's issuer with the configured key.
- **Models:** with no provider set up, the explanation is built from the findings. If an Ollama server on your own machine answers the page, the page asks it for the explanation.
- **API:** `POST /token/mint`, `POST /token/verify`, `GET /adversary`, `GET /threat-model`, `POST /grant/lint`, `GET /llm` and `GET /healthz`.
- **Data:** there is no database. Tokens are not stored and cannot be revoked before they expire.
- **Not included:** a media server, rate limits and sign-in.
- **More:** a longer reference is in `docs/DETAILS.md`, written before this page.
