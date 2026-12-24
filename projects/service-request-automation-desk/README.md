# Service Request Automation Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://service-request-automation-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A hospital help desk opens the same accounts by hand all month. This desk ranks which repeat
ticket is worth automating, runs the top one as a self-service request, and recovers when the
connected system fails halfway.

**Live demo: [service-request-automation-desk-demo.tanglement.dev](https://service-request-automation-desk-demo.tanglement.dev)**

All tickets, staff IDs and systems are invented, and the connected services are simulated.

![The ranked ticket backlog above the access request form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-request-automation-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **System access for new or moved staff** ranks first with a score of 21.5. Press **Vote** beside **Remove access when staff leave**, and its score goes from 8.8 to 9.1.
2. Press **Submit request** with the values already filled in. The request waits for two approvals, because the system holds patient data. Approve it as the supervisor, then as the security officer.
3. Read the calls. The first one saved the account but its reply timed out. The second try got the same account back, and the request ends as **Closed complete** with one account.
4. Set **Identity service behaviour** to **Down**, submit again and give both approvals. Three tries fail, and the request shows **Needs attention** with a likely cause.
5. Press **Replay after service is restored**. It closes, again with one account.

## What it does

| Part | What it does |
|---|---|
| Automation backlog | Seven repeat ticket types, ranked, with votes |
| Request system access | The form, with a choice of how the identity service behaves |
| Flow runs | Approvals, each call with its status, and the way out of a failure |
| Measured since reset | Requests closed and minutes of desk work avoided |

## Why it is built this way

- **A retry does not open a second account.** Each call carries a key made of the request number and the step, and the service returns the saved account for a key it knows. The limit: a second request for the same person has a new number, so it opens another account.
- **Failures that can pass are retried.** No answer, a rate limit or a server error gets up to three tries. The limit: the waits are a quarter and half a second, so a longer outage needs a person to press replay.
- **Approvals come before the first call, in order.** The supervisor goes first. Patient data or an administrator role adds the security officer. The limit: approving is a button, and there is no sign-in behind it.
- **The ranking weighs more than hours.** It uses hours, reopened tickets, staff votes, how much can be automated and the days to build. The limit: votes can outweigh the rest. With 50 extra votes, the second type moved to first.
- **The rules live in platform-style script files.** The app and the tests load the files in `servicenow/` as they are. The limit: they have not been run on the real platform.

![A finished run: the reply was lost, the retry found the same account](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-request-automation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> S[Node server]
  S --> P[Policy and backlog scripts]
  S --> A{Approvals complete?}
  A -->|yes| I[Create account: simulated identity service]
  I -->|saved| C[Record access: simulated asset database]
  I -->|can pass| I
  C --> D[Closed complete]
  I -->|three tries failed| N[Needs attention]
  N -->|replay| I
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain JavaScript and HTML |
| Server | JavaScript on Node, using `node:http` |
| Rules | Two script files, loaded with `node:vm` |
| Tests | `node:test`, 6 tests |

There are no npm packages to install.

## Run it

Needs Node 18 or newer.

```bash
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Real calls, simulated services:** the server calls its own stand-in services over HTTP. Each call has a time limit of 4 seconds.
- **Four behaviours:** healthy, saves but the reply times out, fails twice, and down.
- **Replay:** it uses the same keys, so work that was already saved is found and not repeated. In the demo it also sets the service back to healthy.
- **Causes:** the text beside a failure comes from the HTTP status, for example a rejected credential or a rate limit.
- **Minutes avoided:** each closed request counts as 25 minutes, the sample figure for this ticket type. It is not a measured saving.
- **Data:** held in memory and shared by visitors. A restart clears it, and so does the next request after 100.
- **Tests:** ranking, approval order, the lost reply, an outage with replay, two failures in a row, and bad input.
- **Not included:** a real ticket platform, sign-in and email.
