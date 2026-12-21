# youth-support-triage-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-blue)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/node-22-green)](https://nodejs.org/)

![youth-support-triage-desk](docs/screenshot.png)

A young person writes to a digital mental health service. The desk decides who should answer, how fast, and why: a crisis hand-off that pages the on-call clinician, a care navigator within the hour, a coach the next day, or self-guided tools with no staff queue. Every decision names the rule that fired, and the audit log never holds the message text.

**Live:** https://youth-support-triage-desk-demo.tanglement.ai. Synthetic data only.

## Try this

1. Open the live demo, press **Self-harm language**, then **Send message**. The case is urgent and the on-call clinician is paged (5 minute target).
2. Press **Send again (same key)**. The same case comes back; nothing new is created or paged. A phone on a bad connection can retry safely.
3. Press **Feeling hopeless (age 14)** and send. The same words from an 18-year-old go to a care navigator; from a 14-year-old they are escalated to the on-call clinician.
4. Press **Exam stress**. No staff queue: the person is offered a breathing exercise and a sleep diary straight away.
5. In the staff queue press **Acknowledge** on the urgent case, then read the audit log and the health counters (also at `/metrics`).

## Architecture

- Rules before models: a safeguarding decision has to be explainable to a clinician, so each route lists the rules behind it.
- Intake is idempotent on a client key; retries never create a second case or a second page.
- Audit events hold length and age only. The case keeps a 60-character excerpt for the coach.
- Counts, p95 triage time and the audit log come from the same code path that does the work, so the numbers cannot drift from what happened.
- The web client is a React single page built for a phone first: 44 px touch targets, labelled fields, a live region for the decision, visible focus, and colour never the only signal.
- The five design decisions are at `/api/architecture`.

## Technical details

TypeScript on Node 22 (type stripping, no build step for the server), React 18 front end bundled with esbuild, no database: the queue, events and metrics are in memory per browser session for the demo (`src/store.ts`); in production they would sit in a durable store with the on-call page going to a real pager. Rules are in `src/triage.ts`. Endpoints: `POST /api/messages` (`key`, `age`, `text`), `GET /api/queue`, `POST /api/queue/{id}/ack`, `/api/audit`, `/api/metrics`, `/metrics`, `/api/architecture`, `/health`.

```sh
npm install && npm run typecheck && npm test && npm run build:web
npm start
```
