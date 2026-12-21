# Approval flow bridge

Forms, approvals and reminders that run on a Node.js backend and reach Microsoft 365 (Teams and SharePoint) through a Graph-style API, with a React console on top.

## What it shows

A person submits a request. A small flow decides who has to approve it, posts a card to a Teams channel, waits, nags when the approver is slow, escalates when they stay silent, and writes the result to a SharePoint list. Every call to the Microsoft-style API carries a short-lived bearer token that only holds the scopes that step needs.

The Microsoft Graph side is a stand-in served by this app. It copies the URL shape, status codes and scope rules, but it is not a Microsoft tenant and holds no real data. The flow runtime is Node-RED style (nodes wired by output), not Node-RED itself.

## Try it (about 3 minutes)

1. On **Approvals**, press **Start the flow** (a $1,800 expense from Alex). It waits for a manager.
2. Under "Act as" pick Raj (finance) and press Approve. It is refused: Raj is not the approver for this step.
3. Press **+24 h**. A reminder lands in the Teams card on the right.
4. Pick Mia (line manager) and press Approve. The SharePoint list gets an item.
5. Open **Flow definition** to see the nodes the run went through, then **Sign-in checks** and press each button: a missing, tampered, expired or under-scoped token is refused.

Try the access request flow too: under 7 days goes to the manager, more goes to a director.

## Why it is built this way

- Routing, approvers and deadlines live in flow data, so a new approval path is a new flow, not new code.
- The flow runtime calls the Graph API over HTTP with a token per scope, the same way it would call a real tenant, so swapping in a real tenant changes the base URL and the token source.
- Time is a clock the runtime owns, so reminders and escalations can be tested and demonstrated without waiting.
- The approver must hold the role for the step (or be the escalation target after the deadline), and nobody approves their own request.

## Technical details

- Node 20, no runtime dependencies; the server is `node:http` plus a server-sent events stream for live updates.
- `src/engine.js`: flow runner (start, validate, switch, teams-post, sp-item, approval, end), reminders and escalation on `tick`.
- `src/graph.js`: Graph-style endpoints `POST /graph/v1.0/teams/{t}/channels/{c}/messages` (scope `ChatMessage.Send`) and `POST /graph/v1.0/sites/{s}/lists/{l}/items` (scope `Sites.ReadWrite.All`).
- `src/jwt.js`: HS256 tokens with issuer, audience, expiry and scope checks, constant-time signature compare; `POST /auth/token` issues scoped tokens for a client-credentials style client.
- `web/app.jsx`: React 18 console, bundled with esbuild in the Docker build.
- State is in memory and resets on restart. `GET /health` returns 200.
- Tests: `npm test` (node:test, 8 cases: routing, role checks, reminders and escalation, double decision, input validation, token checks).
