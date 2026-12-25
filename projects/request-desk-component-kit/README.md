# Request Desk and Component Kit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://request-desk-component-kit-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A team needs one place to ask for work, track it, and make sure a request flagged
for security review is approved by the right person. This app does that, and its table, form, badge
and message are separate parts that other pages can reuse.

**Live demo: [request-desk-component-kit-demo.tanglement.dev](https://request-desk-component-kit-demo.tanglement.dev)**

The requests and users are invented.

![The request list with one request open and its history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/request-desk-component-kit/docs/main.webp)

## Try it

1. Press **Ana (requester)**. Type a **Title** of five letters or more, tick **Needs security review** and press **Submit**. Open your row and press the button "Move to in review". It is refused.
2. Press **Raj (engineer)**, open the same row and move it to in review. Then try to approve it. It is refused.
3. Press **Mei (security reviewer)**, open the row and approve it. The history lists who did what.
4. Submit a request titled "Fix". The form says the title needs 5 characters.
5. Submit a longer title, then press **Submit the same request again (a retry)**. The page says nothing was duplicated.

## What it does

| Part | What it does |
|---|---|
| Sign in | Offers three sample users and gets a signed token for the one you press |
| Requests | A list with status filter, search, paging, detail and history |
| New request | Title, detail, priority and a security-review flag |
| What the page called | Recent requests to the server with their status codes |
| Framework snippets | Sample Angular, React and Vue code for using the table, shown but not run |

## Why it is built this way

- **The server checks the moves.** A requester cannot change a status. A flagged request can be approved only by the security reviewer. An engineer can still reject it before it is approved.
- **Statuses move one way.** New goes to in review or rejected, in review to approved or rejected, and approved to done. Other moves are refused.
- **A retry does not create a second request.** After a request is created, the same user sending a well-formed request with the same `Idempotency-Key` gets that request back as it is now. A submission without a key, or with a new one, is treated as new.
- **The parts are web components.** `kit-table`, `kit-form`, `kit-badge` and `kit-toast` are custom elements with no framework behind them.
- **Tokens stand in for sign-in.** They are signed and last an hour. Anyone can ask for any sample user's token, so this shows role checks and not identity.

![A requester being refused a status change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/request-desk-component-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page and web components] -->|JSON with a token| S[Node HTTP server]
  S --> A[Token checks]
  S --> R[Status and field rules]
  R --> M[(In-memory store)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | JavaScript |
| Server | `node:http` |
| Tokens | HMAC with `node:crypto` |
| Front end | Custom elements |
| Storage | In memory |
| Tests | `node:test` |

## Run it

Needs Node.js (the Dockerfile uses 22). There is nothing to install.

```bash
cd projects/request-desk-component-kit
npm test
npm start
```

Then open port 8080 on your machine, or the port you set in `PORT`.

## Technical details

- **Routes:** `GET /api/contract` lists the request routes.
- **Field limits:** titles that are too short or too long, and very long details, are refused.
- **Size limits:** request bodies up to 16384 bytes and list pages up to 50 rows.
- **Data:** shared by all visitors and reset when the server restarts.
- **Signing key:** set `TOKEN_SECRET`. Without it a built-in demo key is used, so tokens can be forged.
- **Not included:** a database, a sign-in service, and running Angular, React or Vue code.
