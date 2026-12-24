# Scoped, short-lived access for AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-scoped-access-oidc-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that let an AI agent act on their systems often hand it a long-lived password. This app
shows another way: the agent asks only for what one task needs, gets a token that expires in minutes,
and needs a person behind it for production or for reading a secret value.

**Live demo: [agent-scoped-access-oidc-demo.tanglement.ai](https://agent-scoped-access-oidc-demo.tanglement.ai)**

All agents, people, customers and secrets are invented.

![Buttons for each access step beside the current token and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-scoped-access-oidc/docs/main.webp)

## Try it

1. Press **deploy-agent: logs:read**. A token is issued for 600 seconds. Press **Try it with deploy:prod** and it is refused, because that scope needs a person.
2. Press **Read checkout logs**, **Read billing logs** and **Deploy to staging**. The first is allowed. Billing is not one of this agent's services, and the token has no deploy scope.
3. Press **As dana (no release group)**, then **As sam (release)**. Only sam gets a token. Press **Deploy to prod with current token** and the deploy is allowed, on behalf of sam.
4. Press **Customer in EU** and **Customer in US**. The support agent reads the first and is refused the second.
5. Press **Revoke current token**, then **Read checkout logs**. The call is refused as revoked. **Reset** starts over.

## What it does

| Part | What it does |
|---|---|
| Issuer | Publishes OpenID discovery and public keys, and issues signed tokens to registered agents |
| Token exchange | Swaps a person's ID token for a token that names the person and the agent |
| API policy | Checks the token, then the scope, then service or region limits |
| Rotate signing key | With its neighbours: skip the clock ahead or revoke a token |
| Audit log | Recent decisions, with the reason for a refusal |

## Why it is built this way

- **An agent's own password does not reach production.** A client credentials request for `deploy:prod` or `vault:read` is refused. Limit: the demo sign-in takes a user name and no password, so it does not prove a person is there.
- **A delegated token gets the overlap only.** Each requested scope must be allowed to the agent and held by the person, or the request is refused. It lives at most five minutes. Limit: service and region limits come from the agent, not the person.
- **The protected routes check the token before the policy.** Signature, issuer, audience, expiry and the revocation list are read for the logs, deploy, customer and vault calls. Limit: the page's state route and the operator buttons need no token.
- **A key rotation keeps used access tokens valid at the API.** The API keeps each key it has fetched, so a token signed with an older one still verifies. Limit: the published list holds the newest two keys, so after two rotations a token whose key the API never fetched is refused.

![Refusals and approvals in the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-scoped-access-oidc/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> I[Issuer: token endpoint]
  B --> A[API policy]
  I -->|signed JWT| B
  A -->|fetch public keys| I
  A -->|read revocation list| I
  A --> L[Audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Uvicorn |
| Tokens | RS256 signed tokens, made and checked with `cryptography` |
| Standards | OAuth 2.0 client credentials, RFC 8693 token exchange, OpenID discovery and JWKS |
| Page | One static HTML file |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. The app is at http://127.0.0.1:8072.

```bash
cd projects/agent-scoped-access-oidc
./run.sh setup
./run.sh test
./run.sh serve
```

## Technical details

- **State:** keys, revocations and the audit log live in memory in one copy shared by all visitors. A restart makes new keys and clears the rest.
- **Operator buttons:** skipping the clock, rotating the key, revoking and resetting have no sign-in. Another visitor can change what you see.
- **Secrets:** the client secrets are fixed demo values. Vault values are invented and shown cut short.
- **Clock:** expiry is shown by adding an offset to the server clock.
- **Network:** the API's key fetch is a function call, not HTTP.
- **Not included:** a login flow with redirects, refresh tokens, a database and TLS.
- **Tests cover:** scopes, service and region rules, delegation, forged and missing tokens, expiry, revocation and rotation.
