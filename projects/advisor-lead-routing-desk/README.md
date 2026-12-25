# Advisor lead routing desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://advisor-lead-routing-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A family fills in a form asking for help finding senior care. This app summarizes the
request, picks an advisor who fits, and shows each step as it happens. If the advisor
system fails, the lead is retried and then held for a person to resend.

**Live demo: [advisor-lead-routing-desk.demo.tanglement.ai](https://advisor-lead-routing-desk.demo.tanglement.ai)**

All families and advisors are invented. There is no sign-in.

![A submitted inquiry with its events, summary and the advisors ruled out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/advisor-lead-routing-desk/docs/main.webp)

## Try it

1. **Mom left the house at night** is loaded. Press **Submit inquiry**. Events stream in, the lead is marked this week, and a table shows each advisor's score or why they were left out.
2. Press **Submit inquiry** again. The timeline adds a line that the inquiry was already seen.
3. Press **Dad is being discharged Friday**, set **Advisor CRM** to **down** and press **Submit inquiry**. After four failed tries the lead is held.
4. Press **Replay from dead-letter queue**. The advisor gets the lead.
5. Set **Advisor CRM** to **healthy**, press **Text that tries to steer the router**, tick **Summarise with a live model** and press **Submit inquiry**. The card says who wrote the summary. If a check rejects the model, you see its answer and which check failed.

## What it does

| Part | What it does |
|---|---|
| Family inquiry | Sample inquiries, the message, metro, language, the advisor system switch, a ranking flag, the live model tick and a reset |
| Live tracking | The lead's events, streamed as they happen |
| What the advisor sees | Urgency, care type, summary, model checks and the scoring of each advisor |
| Advisor team | Each advisor's metros, languages, specialties and open cases |
| Eval score | The rules reader measured on labelled inquiries, with its misses |
| Experiment: routing flag | One simulated week run through both ways of ranking advisors |

## How the AI is kept honest

- **The model reads, code picks the advisor.** The model returns care type, urgency and a summary. Code filters advisors by metro, language, specialty and capacity, then ranks them. The limit: the care type it filters on can come from the model, after the checks below.
- **A model reading is checked before use.** It may not lower urgency when the redacted text matches a safety pattern, miss memory care when that text matches a memory pattern, carry a phone number or email that the redaction below catches, or run past 400 characters. A failure falls back to the rules reading. The checks do not judge the wording, so a wrong fact written in words passes.
- **Common contact details are removed before the model is asked.** A plain email address and a phone such as `602-555-0142` are replaced. Other formats can reach the model.
- **A repeat is ignored while the first lead is on the desk.** The desk holds the 30 newest leads. The key is the metro plus the message, ignoring capitals and outer spaces. Change one character and it counts as new. Changing only the language still counts as a repeat.
- **A failed delivery is kept.** After four tries the lead waits for **Replay from dead-letter queue**. It is lost on a restart, on **Reset desk**, or when newer leads or desks push it out.

![A rejected model answer with the checks it failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/advisor-lead-routing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|POST a lead| A[NestJS API]
  A --> R[Redact contact details]
  R -->|optional| M[Model gateway]
  R --> K[Rules reader]
  M --> C[Checks]
  C --> P[Routing code]
  K --> P
  P --> D[Simulated advisor CRM]
  A -->|server-sent events| B
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript and NestJS on Node 22 |
| Page | React 18, built with Vite |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, or none |
| Tests | Node's built-in test runner |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run build
npm start    # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the rules reader writes each summary.

## Technical details

- **API:** `POST /api/leads` returns 202 for a valid lead. `GET /api/leads/:id/events` streams events. `POST /api/leads/:id/replay` resends a held lead. `GET /health` reports the service is up.
- **Retries:** the waits are 500, 1000 and 2000 ms. **flaky** fails twice and then succeeds.
- **No match:** if no advisor fits, the lead goes to a team lead queue.
- **One model call at a time:** while one is running, other leads use the rules reader.
- **Privacy:** each browser gets its own desk, named by a random id. The server keeps at most 200 desks and 30 leads per desk.
- **Eval:** 19 hand-written inquiries, scored on the rules reader. It guards against regressions and is not a measure of real traffic.
- **Limits:** state is in memory and lost on restart. The queue and the advisor system are simulated inside the app.
