# Clinic Phone Agent Runtime

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinic-phone-agent-runtime.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

An animal clinic lets an automated agent answer its phone and text messages.
This app is the part behind that agent. It decides what the agent may do, handles a clinic system that goes down,
and keeps a record of who touched private data.

**Live demo: [clinic-phone-agent-runtime.demo.tanglement.ai](https://clinic-phone-agent-runtime.demo.tanglement.ai)**

The clinic, people, pets and phone numbers are invented. No real call or text is made.

![A booking call on the left, with the steps the runtime took on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-phone-agent-runtime/docs/main.webp)

## Try it

1. On the **Call** tab press **Book shots**, then press the suggested reply under the conversation, twice. The agent offers two times and books the second. **Under the hood** shows each step it took.
2. Press **Emergency** and then the suggested reply. The agent sends the caller to the on-call vet and ends the call without booking.
3. Press **Refill needs ZIP (SMS)** and send the three suggested replies. The wrong ZIP code is refused, and the right one lets the refill through.
4. Open **Practice system** and press **Down**. Go back to **Call**, press **Book shots** and send two replies. The agent says the request is saved.
5. Return to **Practice system** and press **Healthy**, then **Recover and replay the outbox**. The saved booking goes through and one text is listed.

## Screens

| Screen | What it does |
|---|---|
| Call | A practice phone call or text chat, with the runtime's steps beside it |
| Practice system | Makes the clinic's software slow or unavailable, and shows bookings that wait |
| Audit and PHI | Shows the access record, checks it, and tries out the redaction |
| Clinic intelligence | Runs GraphQL queries over the call history |
| Load and line limit | Sends 200 practice calls against a limit of 32 or 96 lines |

One more tab shows signed text and voice webhooks: an accepted one, a changed one and a repeated one.

## Why it is built this way

No language model is used. Fixed word rules stand in for one, and each step they ask for passes the same checks a model's would.

- **Account requests wait for the right ZIP code.** Refills, balances and cancellations are blocked in code until it matches. Two misses send the caller to the front desk, but a new call starts the count again. Booking a visit does not need it.
- **A recognised emergency skips booking.** Phrases such as "ate chocolate" or "collapsed" lead to the vet. The list is short: "he drank bleach" was not understood. An emergency about a neighbor's pet is turned away by the privacy rule.
- **In a clinic outage, a known caller's booking waits.** It is booked once when the system returns. If the time is gone, the caller gets an apology and staff a task. A new caller goes to the front desk, unbooked. A restart loses the waiting list.
- **An edited audit entry is found.** Each entry carries a hash of the one before it. Someone able to rewrite the whole record could still hide a change.
- **Phone and card numbers are cut from the stored transcript.** A phone number without spaces or dashes stays in. Raw words from voice webhooks stay in memory.

![The practice system after an outage, with the saved booking marked done and one text sent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinic-phone-agent-runtime/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Call over WebSocket] --> S[Session]
  T[Signed webhooks] --> S
  S --> G[Redaction and guard]
  G --> R[Router and agents, word rules]
  R --> K[Tool checks: arguments and access]
  K --> B[Circuit breaker]
  B --> P[Clinic system, simulated]
  B -->|system down| O[Outbox]
  O --> P
  K --> A[(Audit log)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node 22, with `ws` for live calls |
| Queries | GraphQL over the call history |
| Screen | Plain HTML and browser code |
| Data | In memory, one clinic per browser |
| Tests | The Node test runner |

## Run it

Needs Node 22.18 or newer. There is no build step.

```bash
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Data:** each browser gets its own clinic with 160 earlier calls. The server keeps 40 clinics and drops the least recently used one.
- **Outage:** after 2 failures the runtime stops calling the clinic system for 4 seconds. A worker retries saved bookings every 2 seconds, so step 5 may finish before you press the button.
- **Speech:** no sound is made. Times for hearing and speaking are made up and marked as simulated. The step times in between are measured.
- **Webhooks:** the signature is checked before the agent runs. A repeated message id returns the stored reply.
- **Privacy:** there is no sign-in. The step panel shows the caller's words as typed, so use invented details.
- **Limits:** an offered time is not held, so another caller can take it first. An owner with one pet gets that pet booked, even after naming another.
- **Tests:** they cover booking, emergencies, ZIP checks, the outage, signatures, redaction, the audit log and the line limit.
- **Not included:** a language model, speech recognition, a phone provider account, a database and more than one server.
