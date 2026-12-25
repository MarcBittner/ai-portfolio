# Approval flows that post to Teams and SharePoint

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://approval-flow-graph-bridge-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Requests for money or system access sit in inboxes while people wait. This app routes a
request by its amount or number of days, reminds a silent approver, escalates and records
the result. It talks to a stand-in for Microsoft Teams and SharePoint.

**Live demo: [approval-flow-graph-bridge-demo.tanglement.dev](https://approval-flow-graph-bridge-demo.tanglement.dev)**

The people, requests and amounts are invented.

![A waiting request, the Teams messages and the reminder](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/approval-flow-graph-bridge/docs/main.webp)

## Try it

The demo is shared by its visitors. Press **Reset** first.

1. On **Approvals**, press **Start the flow**. It sends an expense of 1800 dollars from Alex, which waits for a manager.
2. Under **Act as** pick "Raj (finance)" and press **Approve**. It is refused, because Raj cannot decide this step.
3. Press **+24 h**. A reminder appears in the #reminders channel.
4. Pick "Mia (line manager)" and press **Approve**. The SharePoint list gets an item.
5. Open **Sign-in checks** and press **No token**, **Tampered token**, **Expired token** and **Token without the Teams scope**. Each call is refused.

## What it does

| Part | What it does |
|---|---|
| Approvals | Start a request, decide it, move the clock and read the channel and list |
| Flow definition | The steps of a flow, with the ones a run has reached highlighted |
| Sign-in checks | Send bad tokens to the stand-in and see the replies |

## Why it is built this way

- **The route is data.** Steps, roles and deadlines are lists in `src/flows.js`, so a new path is mostly a new entry. Limit: only the step types in `src/engine.js` run.
- **Calls go over HTTP with a scoped token.** The runtime asks for a token with the one scope a call needs. Limit: the token issuer and the Teams and SharePoint side are stand-ins inside this app.
- **Time is a clock the app moves.** Reminders and escalation happen when you press a button, not after a day of waiting. Limit: the clock moves for everyone using that server.
- **The step decides who may approve.** The approver needs the step's role, or the escalation role after the deadline. Limit: there is no sign-in, so a caller can name any person.

![The refused replies on the sign-in checks screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/approval-flow-graph-bridge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React console] --> S[Node HTTP server]
  S --> E[Flow runtime]
  E -->|token request| T[Token issuer stand-in]
  E -->|bearer token| G[Graph-style stand-in]
  S -->|server-sent events| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | JavaScript on Node.js with `node:http`, no package dependencies |
| Console | React, bundled with esbuild in the Docker build |
| Tokens | HS256 signed with `node:crypto` |
| Tests | `node:test` |

## Run it

Use Node.js 22.

```bash
cd projects/approval-flow-graph-bridge
npm install --no-save react@18.3.1 react-dom@18.3.1 esbuild@0.24.2
npx esbuild web/app.jsx --bundle --outfile=public/app.js
node --test tests/engine.test.js
npm start
```

Then open http://localhost:8080.

## Technical details

- **Routes:** an expense up to 500 dollars is approved without a person, up to 2,500 goes to a manager, and above that to finance. Access for up to 7 days goes to a manager, longer to a director.
- **Deadlines:** a manager's expense step is due a reminder 24 hours after it starts and escalation 48 hours after. Other steps have their own times in `src/flows.js`.
- **Stand-in API:** it takes a channel message with the scope `ChatMessage.Send` and a list item with `Sites.ReadWrite.All`, using Graph-style paths. It is not a Microsoft tenant.
- **Flow style:** nodes are wired by output, the way Node-RED wires them. It is not Node-RED.
- **Data:** kept in memory and lost on restart.
- **Tests:** `tests/engine.test.js` covers routing, roles, reminders, escalation, a second decision, bad input and bad tokens.
- **Not included:** sign-in for people, a database, and a connection to a real Microsoft 365.
