# Sign-in and Permission Service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://session-token-auth-service.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A company that serves many restaurants must know who is signing in, what each person may
do, and when a login has been copied. This app is a small service that does that, with a
page where you sign in as sample staff and watch an audit log fill as you go.

**Live demo: [session-token-auth-service.demo.tanglement.ai](https://session-token-auth-service.demo.tanglement.ai)**

The restaurants and staff are invented.

![Sign in, refresh, permission check and audit log panels](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/session-token-auth-service/docs/main.webp)

## Try it

1. Pick `sam@corner-diner.example` in the sign-in list and press **Log in**. In the two lists under **3. Authorize an action**, choose `payouts:read` and `corner-diner`, then press **Check**: denied. Choose `orders:write`: allowed. Choose `harbor-tacos`: denied.
2. Sign in as `kai@support.internal.example`. Support may check `orders:read` on `harbor-tacos`, but `orders:write` is denied.
3. Press **Refresh (rotates)** twice, then **Replay the previous refresh token**. The whole session is revoked. Press **Refresh (rotates)** again: it fails with `session_revoked`.
4. Sign in again, press **Advance clock 301 s**, then **Check**: the access token has expired. Then press **Printer asks for orders:read**, which returns a token; **Printer asks for payouts:read** is refused.
5. Sign in once more, press **Rotate key**, then **Verify my current token**: it still passes. Press **Retire old keys** and verify again: `unknown_kid`. **Reset demo** starts over.

## What it does

- **Sign-in.** Email and password give a short access token and a one-time refresh token.
- **Permissions.** A table of four roles says which actions each may take, and tenants are kept apart.
- **Service tokens.** A program trades its client secret for a token with only the scopes it holds.
- **Key rotation.** A signing key is active, then verify-only, then retired.
- **Audit and counters.** The page lists recent events and counts allowed and denied checks.

![A reused refresh token revoking the session](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/session-token-auth-service/docs/after.webp)

## Why it is built this way

- **Refresh tokens are stored as hashes and work once.** Each refresh hands out a new one. The limit: a refresh token has no expiry time of its own.
- **A reused refresh token revokes the whole session.** The limit: a copy is noticed only when a used token comes back.
- **A token needs the right algorithm, key and signature.** A token that names no algorithm, or has edited claims, is rejected. The limit: one shared secret signs and verifies.
- **The permission check reads the session state.** After you sign out with your own access token, it refuses that token. The limit: the token verify endpoint does not check for sign-out.
- **A staff token stays in its own tenant, apart from support reading orders.** The limit: service tokens are not tied to a tenant.

## Architecture

```mermaid
flowchart LR
  P[Web page] --> H[Node HTTP server]
  H --> A[Auth service]
  A --> S[(In-memory users and sessions)]
  A --> K[(Signing keys)]
  A --> L[Audit log and counters]
```

## Stack

| Part | Used |
|---|---|
| Server | Node 22 running TypeScript directly, no runtime dependencies |
| Cryptography | Node crypto: HMAC, scrypt, timing-safe compare |
| Page | One HTML file |
| Tests | Node test runner |

## Run it

You need Node 22.18 or newer.

```sh
cd projects/session-token-auth-service
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Data:** users and sessions are held in memory. All visitors share them, and **Reset demo** reloads them.
- **Passwords:** the sample staff are built into the code and hashed with scrypt.
- **Limits:** POST bodies over 4000 characters are refused. The audit log keeps the last 200 events.
- **Tests:** sign-in, roles, refresh reuse, expiry, key rotation, tampering, service scopes and sign-out.
- **Not included:** rate limiting on sign-in, a database, and public-key signing for several services.
