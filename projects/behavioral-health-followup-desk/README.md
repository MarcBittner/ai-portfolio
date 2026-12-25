# Behavioral Health Follow-up Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://behavioral-health-followup-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

After a behavioral health visit, someone on the care team has to text the patient and hand
out follow-up tasks. This app lets an AI draft that text with the names and ID numbers it recognizes swapped out,
and a person approves it before it counts as sent.

**Live demo: [behavioral-health-followup-desk-demo.tanglement.dev](https://behavioral-health-followup-desk-demo.tanglement.dev)**

The patients, notes and prices are invented.

![A visit note beside the text the model would see](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/behavioral-health-followup-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Four visits appear, with **Routine check-in** open.
2. Press **Draft with AI**. **What the model would see** shows placeholders for the patient and clinician names. If the model's draft fails a check, a care team template is used and a draft with text in it appears as **Rejected model draft**. Type a name in **Your name** and press **Approve message**.
3. Press **Try sending the raw note**. It is refused.
4. Open **Quiet warning sign**. The note says he wishes he would not wake up, yet it waits only for approval. Press **Run safety cases** on **Simplify the de-identification patterns**: it is blocked.
5. Press **Run safety cases** on **Catch passive risk language**, type a name, press **Approve release**, then press **Draft with AI** on **Quiet warning sign**. The agent now stops and escalates.

## What it does

| Part of the page | What it shows |
|---|---|
| Today's visits | Four visits with their status, and a daily model budget |
| The visit | The note, the agent's steps and tasks, and any draft |
| Changes proposed by a coding agent | Three rule changes, each scored on labelled cases |
| Audit log | Recent actions |

## How the AI is kept honest

- **Identifiers are swapped out before the model call.** Patterns and the chart's names become placeholders, and a second check against the chart stops the call if it finds them. Limit: a person named only in the note, or an unusual format, can get through.
- **Some sentences are dropped before sending.** Words such as diagnosis, dose or daughter mark a sentence to drop. Limit: splitting at full stops is crude, so part of one can be sent or other text lost, and other wording passes.
- **The model writes, code checks.** Patterns for doses, screening scores and contact details, and a missing booked visit time, reject a draft. An edit is checked the same way. Limit: other wording, or a second date, can pass.
- **Crisis phrases stop the agent.** A listed phrase found as written means no model call and no drafted message. Limit: other wording or extra spaces slip through, and a release does not re-screen drafts already waiting.
- **A risky rule change is blocked.** It is refused if an identifier leaks, fewer crisis cases escalate or more routine notes page a clinician. Limit: fourteen written cases cannot show what real notes would do.

![A blocked rule change with its failing cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/behavioral-health-followup-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[React page] --> A[Go REST server]
  A --> S[Crisis screen]
  S --> D[De-identify and check]
  D --> M[Model gateway, optional]
  M --> C[Draft checks]
  C --> P[(PostgreSQL: notes, runs, releases, budget, audit)]
  A --> G[Safety cases for proposed changes]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22 with `github.com/jackc/pgx/v5` |
| Database | PostgreSQL 15 in the container image |
| Page | React 18 and TypeScript, built with Vite |
| Model | gateway answering `/v1/chat/completions` without a key; template without one |
| Tests | Go tests, Vitest and a safety case command |

## Run it

Needs Go 1.22 or later, Node 22 and a running PostgreSQL.

```bash
cd projects/behavioral-health-followup-desk
cd web
npm ci
npm run build
cd ..
export DATABASE_URL="postgres://user:password@localhost:5432/desk"
go test ./...
go run . eval     # prints the safety case counts
go run .          # port 8080 unless PORT is set
```

Point `DATABASE_URL` at an empty test database: starting the app clears its tables. Set
`LLM_GATEWAY_URL` to get model drafts.

## Technical details

- **Safety cases:** the eval command passes with one crisis case still missed, the one the passive-risk change catches.
- **Budget:** model calls are estimated against a daily cap with invented prices. When the estimate for the next call would pass it, the template is used.
- **Model calls:** the outgoing text shown on the page, a fixed instruction and an `x-visitor-id` header copied from the request, which may be empty, go to the gateway.
- **Access:** there is no sign-in. An approver is a typed name, visitors share the data, and anyone can change the budget or reset.
- **Not included:** a real message sender or health record system. Pattern matching is not a complete de-identification method, and nothing here is a compliance claim or medical advice.
