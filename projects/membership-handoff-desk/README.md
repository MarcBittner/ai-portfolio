# Membership handoff desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://membership-handoff-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=white)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A professional association sells memberships online, certifies members by exam and renews them each year. Several systems have to agree about each person. This desk shows where a handoff between them was dropped, sent twice or left waiting for a business decision, and lets the team fix it.

**Live demo: [membership-handoff-desk-demo.tanglement.dev](https://membership-handoff-desk-demo.tanglement.dev)**

All members, events and prices are invented.

![Morning traffic with a timing out CRM: stuck members, open questions and the incoming event list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/membership-handoff-desk/docs/main.webp)

## Try it

1. On **Handoffs**, set **CRM** to "timing out" and **Data platform** to "answers OK, saves nothing", then press **Send morning traffic**. You will see 6 members stuck, 2 questions for Marketing and 12 records missing.
2. Open **Rules from Marketing** and press **Preview the change**. A table lists each member whose notice or renewal price would differ. Press **Apply this change**.
3. Open **Questions for Marketing**. Press **Only after they renew**, then **Refund it**. The held events are released.
4. Back on **Handoffs**, set both systems to "working" and press **Run retries**.
5. Open **Data completeness** and press **Resend missing records**. The list reads "Nothing is missing."

## Screens

Four tabs on one page.

- **Handoffs** is the first tab: break a system, send traffic, read why each event was accepted, held or refused, and see each member.
- **Resend missing records** sits on the Data completeness tab, which compares what each system should hold with what it holds.

The Rules from Marketing tab shows the rules in force and drafts a change from plain words, with a preview of who is affected. The Questions for Marketing tab holds cases the rules do not cover, each with two answers.

## How the AI is kept honest

- **The model drafts, a person applies.** A draft waits until **Apply this change** is pressed. If the rules moved after the preview, the server refuses it and asks for a new one.
- **The draft is limited to five known rules.** Code checks each value against its allowed range. A sixth kind of rule needs a developer.
- **A number the model adds is held back.** Its numbers are compared with those in your request and in the rule today, so "two weeks" read as 14 is held back. Limit: the rule-based reader misreads some words and decimals. "Two weeks" becomes 2 days there, so read the preview.
- **A missing model does not stop the work.** A rule-based reader handles the request if the model call fails or its reply holds no readable JSON. It understands far less. The screen names which reader answered.

Member status, notices, prices and delivery are plain code. The model's one job is drafting rule changes.

![Data completeness: the data platform holds fewer records than it should, with each missing one listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/membership-handoff-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Website, store, exam platform] -->|signed webhook| I[Intake: signature, shape, duplicate check]
  I -->|no rule or too early| H[Held]
  I --> O[Delivery and retries]
  H --> O
  O --> T[Member system, CRM, email, data platform]
  T --> R[Completeness check]
  M[Plain-words request] --> G[Model gateway] --> V[Range and number checks] --> P[Preview] --> O
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript on both sides |
| Server | Node 22 standard library HTTP server |
| Screens | React 19, built with Vite |
| AI | A shared model gateway, plus a rule-based reader |
| Tests | Vitest: intake, delivery, rules and the HTTP routes |

## Run it

Needs Node 22.

```bash
cd projects/membership-handoff-desk
npm ci
npm run typecheck && npm run build && npm test
npm start   # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the rule-based reader answers.

## Technical details

Delivery rules:

- **A repeated event is applied once.** Each event id is remembered and each delivery carries a key built from the system and the event. The memory lasts as long as the workspace.
- **An early event waits.** An exam result that arrives before the order is held, then released when the order comes in.
- **A success reply is not taken as proof.** The completeness screen counts records held, so it finds a system that answered OK and saved nothing.

Webhooks are signed with HMAC SHA-256 and posted to `/api/webhooks`. The signing secret is a fixed demo value in the code, so it shows the check and protects nothing. A real integration would keep a secret for each sender.

State is held in memory, one workspace per browser, for up to 200 browsers. It is lost when the server restarts. A workspace takes up to 100 events; **Reset** starts over. Request bodies are limited to 4,000 characters and a rule request to 500.

With **Run retries**, a delivery is marked failed after 4 tries; **Replay failed** tries it again. Retries run when you press the button, not on a timer. The date is fixed at 1 March 2027 so results repeat.

The text you type under **Rules from Marketing** is sent to the model gateway with the current rules. Do not paste personal data.

Not included: real connections to a store, CRM or email tool, a database, sign-in, roles and an audit trail.
