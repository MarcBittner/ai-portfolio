# Clinic Phone Agent Runtime

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinic-phone-agent-runtime.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

An animal clinic lets an automated agent answer its phone and text messages.
This app is the part behind that agent. It limits the agent, handles outages,
and keeps an audit record.

**Live demo: [clinic-phone-agent-runtime.demo.tanglement.ai](https://clinic-phone-agent-runtime.demo.tanglement.ai)**

The clinic, people, pets and phone numbers are invented. No real call or text is made.

![A booking call on the left, with the steps the runtime took on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-phone-agent-runtime/docs/main.webp)

## Try it

1. On the **Call** tab press **Book shots**, then press the suggested reply under the conversation, twice. The agent offers two times and books the second.
2. Press **Emergency** and then the suggested reply. The agent sends the caller to the on-call vet and ends the call without booking.
3. Press **Refill needs ZIP (SMS)** and send the three suggested replies. The wrong ZIP code is refused; the right one passes.
4. Open **Practice system** and press **Down**. Go back to **Call**, press **Book shots** and send two replies. The agent says the request is saved.
5. Return to **Practice system** and press **Healthy**, then **Recover and replay the outbox**. The saved booking goes through and its confirmation text is listed.

## Screens

| Screen | What it does |
|---|---|
| Call | A practice phone call or text chat, with the runtime's steps beside it |
| Practice system | Makes the clinic's software slow or unavailable, and shows bookings that wait |
| Audit and PHI | Shows the access record, checks it, and tries out the redaction |
| Clinic intelligence | Runs GraphQL queries over the call history |
| Load and line limit | Sends 200 practice calls against a limit of 32 or 96 lines |

One more tab shows signed webhooks.

## Why it is built this way

No language model is used. Fixed word rules stand in for one.

- **Account requests wait for the right ZIP code.** Refills, balances and cancellations are blocked in code until it matches. Two replies with a wrong five-digit code send the caller to the front desk, but a new call starts the count again.
- **Some emergency phrases skip booking.** "My dog ate chocolate" goes straight to the vet. The list is short: "he drank bleach" was not understood, and "Biscuit is vomiting after chocolate" was offered a booking. The privacy rule runs first, so "my friend saw my dog collapsed" is turned away.
- **A booking made during an outage waits in a queue.** It is sent when the system returns. If the time was taken meanwhile, the caller gets an apology and staff get a task. A restart loses the waiting list. Booking a time again after cancelling it in the same chat can be lost.
- **An edited audit entry is found.** Entries are chained by hashes. Someone able to rewrite the record could still hide a change.

![The practice system after an outage, with the saved booking marked done](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-phone-agent-runtime/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Call over WebSocket] --> S[Session]
  T[Signed webhooks] --> S
  S --> G[Redaction and guard]
  G --> R[Router and agents, word rules]
  R --> K[Tool checks: arguments and access]
  K -->|clinic system calls| B[Circuit breaker]
  B --> P[Clinic system, simulated]
  B -->|system down| O[Outbox]
  O --> B
  K --> A[(Audit log)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node 22, with `ws` for live calls |
| Queries | GraphQL over the call history |
| Screen | Plain HTML and browser code |
| Data | In memory |
| Tests | The Node test runner |

## Run it

Needs Node 22.18. There is no build step.

```bash
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Data:** a browser that allows storage keeps its own clinic, seeded with 160 sample calls. The server keeps 40 clinics and drops the least recently used one.
- **Outage:** a worker tries saved bookings every 2 seconds, so step 5 may finish before you press the button.
- **Speech:** no sound is made. Times for hearing and speaking are made up. The call steps mark them as simulated, but the load table does not. The step times in between are measured.
- **Webhooks:** the signature is checked before the agent runs.
- **Privacy:** there is no sign-in. Parts of the step panel show the caller's words as typed, so use invented details.
- **Limits:** an offered time is not held, so another caller can take it first. An owner with one pet gets that pet booked, even after naming another.
- **Not included:** speech recognition, a phone provider account, a database and more than one server.
