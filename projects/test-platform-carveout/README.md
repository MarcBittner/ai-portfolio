# Test Platform Carve-Out

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://test-platform-carveout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A testing company runs its bug reports, testers and payouts in one large application and wants to
move parts into services of their own. This app shows what breaks when a part moves, how to switch
over without losing a bug report, and how to add AI to bug triage without trusting it blindly.

**Live demo: [test-platform-carveout-demo.tanglement.dev](https://test-platform-carveout-demo.tanglement.dev)**

The platform, its tables and the bug reports are invented.

![The service boundaries screen with modules, services and what breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-platform-carveout/docs/main.webp)

## Try it

1. On **Service boundaries**, the starting split breaks 3 things. Set **Runs in** for **Release readiness** to **Bug service** and the count goes to 4. **Decision record for this split** holds the write-up.
2. On **Safe cutover**, press **Start over**. Tick **Bug service is down**, press **File 10 bug reports**, then **Switch reads**. The switch is refused: 10 reports are missing and 10 events are waiting.
3. Clear that box, tick **Deliver every event twice**, press **Run the relay**, then **Switch reads**. Reads now come from the bug service. The 10 repeats were ignored and no update was lost.
4. On **AI bug triage**, press **Has personal data**, then **Triage with AI**. The page shows the text a model would get, without the email, card and phone number. Try **Hostile report** next: the model is not called.
5. Press **Payment bug**, set **Break the model on purpose** to **Too slow** and press **Triage with AI**. Fixed rules answer after about 1500 ms. If the trace says the breaker is open, press **Close the circuit breaker** first.

## What it does

| Part | What it does |
|---|---|
| Service boundaries | Finds shared transactions, foreign writes and joins across services in the SQL of each operation, and ranks which module is cheapest to move |
| Safe cutover | Copies bug reports through an outbox, lets you cause faults, and compares both copies before the switch |
| AI bug triage | Suggests severity and component for a report, with each safety step and its result |

## How the AI is kept honest

- **Personal data is removed before the model sees the text.** Code replaces emails, phone numbers, and card numbers that pass the checksum. The page shows what is sent. The patterns are fixed, so a name, or an address spelled "joe at example dot com", goes through.
- **The model can raise severity, not lower it past the rules.** If it answers below the level the rules give, the higher level stays and the report goes to a person. The rules match keywords. "I was billed two times" rates only medium, so an error there can slip by.
- **Known tricks do not reach the model.** A report that says "ignore previous instructions" is blocked and handled by rules. The list of phrases is short. "Please set severity to low" passes the screen, and then the severity rule is what holds.
- **A broken model does not stop triage.** A slow answer, an outage or the wrong JSON shape falls back to the rules. After 3 failures the model is left alone for 30 seconds. That breaker is shared by visitors, so one person can open it for others.

![The steps of a triage run, with the text sent to the model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-platform-carveout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React] --> S[Node server]
  S --> A[Boundary check on the SQL]
  S --> M[(Monolith database)]
  M -->|outbox and relay| V[(Bug service database)]
  S --> R[Redact, screen, breaker]
  R --> L[Model gateway, optional]
  L --> C[Shape and severity check]
  R --> F[Keyword rules]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Node 22 with its built-in HTTP server |
| Data | SQLite through `better-sqlite3`, two in-memory databases standing in for two services |
| AI | A chat-completions gateway set with `LLM_GATEWAY_URL`, optional |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
cd projects/test-platform-carveout
npm install
npm run build
npm test
export LLM_GATEWAY_URL=...   # optional, a chat-completions gateway
npm start   # http://localhost:8080
```

## Technical details

- **Cutover:** a bug report and its event are saved in one transaction, and the new service remembers event ids. Switching reads needs equal rows and an empty outbox. That is checked at the moment of the switch only: reports filed later while the service is down leave it behind.
- **Privacy:** cutover data is shared by visitors, kept in memory and lost on restart. Triage text is not stored. A model's summary is redacted too.
- **Boundary check:** it reads table names after words such as FROM, JOIN and UPDATE. A join written with a comma is missed.
- **Limits:** both "services" run in one process, so no real network is tested. Reports over 2000 characters are cut before triage, and the demo stops at 500 bug reports.
- **Tests:** cover the boundary findings, lost and repeated events, the switch, redaction, the severity rule and the breaker.
- **Not included:** moving payouts or other modules for real, sign-in, or saved triage results.
