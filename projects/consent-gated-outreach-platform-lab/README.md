# Consent-Gated Outreach Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://consent-gated-outreach-platform-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Companies may only email or text people who agreed to it. That gets hard when consent lives in another system,
updates arrive late or twice, and the message provider goes down.
This lab lets you cause those failures and see which messages still go out.

**Live demo: [consent-gated-outreach-platform-lab-demo.tanglement.ai](https://consent-gated-outreach-platform-lab-demo.tanglement.ai)**

All companies, people and contact details are invented. No message leaves the app.

![Sync panel with one row that differs from the source, above the contact gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consent-gated-outreach-platform-lab/docs/main.webp)

## Try it

1. Press **Reset everything**, because visitors share one lab. Press **Revoke email consent for acme-p1 (source)**, then **Deliver with a dropped event**. The copy is now wrong in one row. **Reconcile replica against source** repairs it.
2. Press **Grant sms consent for acme-p3 (source)**, then **Deliver scrambled + one duplicate**. One change is applied, the old and repeated ones are ignored, and no row differs.
3. Under **Contact gate**, pick **acme-p1** and **email** and press **Send as acme**: refused, no consent. Do the same with **acme-p6** and **sms**: refused, because consent is unknown. Press **Set clock to 23:00** and send an **sms** to **acme-p2**: refused, quiet hours. Press **Set clock to 14:00**, then **Send as acme** again: it is queued.
4. Press **Burst 8 sends as acme, then 1 as globex**. After a few sends acme gets 429, too many requests. The send for globex still gets through.
5. Press **Take the SMS/email provider down**, then **Run delivery worker** three times. The messages end as dead. Then press **Generate review from the audit log** to read what went wrong.

## What it does

| Part | What it does |
|---|---|
| Sync pipeline | Copies consent changes from the source and shows rows that differ |
| Contact gate | Checks tenant, consent and quiet hours before a send is queued |
| Rate limit | Gives each tenant 5 sends, then 1 per second |
| Delivery outbox | Tries each queued message, retries, and gives up after 3 attempts |
| Post-incident review | Builds findings and a timeline from the audit log |

## Why it is built this way

- **No clear yes means no message.** Unknown consent and unknown people are refused, not guessed. The gate reads the copy, not the source, and only when a message is queued. A person who says no after that moment still gets the message.
- **Order and repeats do not change the result.** Each change carries a number and a row version, and older or repeated ones are ignored. A lost change is different: the copy stays wrong until that change is delivered again, a newer change for that person arrives, or you reconcile.
- **One tenant cannot use up another's sends.** Each tenant has its own allowance. Refused sends count against it too, so a tenant that keeps asking about people without consent slows itself down.
- **The same request is queued once.** Repeat a send with the same `Idempotency-Key` and you get the first result. The key alone decides, even if the second request names another person.
- **A long outage does not cause double sends.** After 3 failed attempts a message is marked dead, and it stays dead when the provider returns. The price is that those messages are not delivered.

![The review after an outage: dead messages, refused sends, and zero duplicate deliveries](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consent-gated-outreach-platform-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[(Source consent)] -->|change events| R[(Replica)]
  S -->|reconcile| R
  B[Browser page] --> L[Tenant check and rate limit]
  L --> G[Contact gate]
  R --> G
  G -->|allowed| O[Outbox]
  O --> W[Delivery worker]
  W --> P[Provider, simulated]
  W --> A[(Audit log)]
  G --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run directly by Node 22, no runtime packages |
| Screen | One HTML page with plain browser code |
| Data | In memory: source, replica, outbox and audit log |
| Tests | The Node test runner |

## Run it

Needs Node 22.18 or newer. There is no build step.

```bash
npm install
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Data:** three tenants with six people each. The rules are in `src/platform.ts`.
- **Quiet hours:** they apply to text messages from 21:00 to 8:00, by a demo clock that you set. Email is not held back.
- **Tenants:** a person of another tenant gets 404, and an unknown id gets 403. So a caller can tell the two apart, although the page says they answer the same.
- **Reload:** the page numbers its keys from one again after a reload. Press **Reset everything** first, or a new send may return an old result.
- **Privacy:** there is no sign-in. The caller names its own tenant, and the state route lists each person's consent.
- **Limits:** state is shared by visitors and resets on restart. The worker runs when you press the button, not on a schedule.
- **Tests:** they cover sync order, drift, the gate, quiet hours, tenants, rate limits, repeated keys and the outage.
- **Not included:** a real provider, a database, a message broker, sign-in and message text.
