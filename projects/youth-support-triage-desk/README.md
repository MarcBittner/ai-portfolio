# Youth Support Triage Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://youth-support-triage-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=white)](https://react.dev/)

A young person writes to a mental health service, and someone has to decide who answers
and how fast. This demo sorts each message with fixed rules, shows why and pages the
on-call clinician for the most urgent ones.

**Live demo: [youth-support-triage-desk.demo.tanglement.ai](https://youth-support-triage-desk.demo.tanglement.ai)**

All messages and names are invented. The page does not reach a real clinician.

![A message form beside the decision and the staff queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/youth-support-triage-desk/docs/main.webp)

## Try it

1. Press **Self-harm language**, then **Send message**. The case is urgent and goes to a crisis hand-off.
2. Press **Send again (same key)**. The same case comes back, and no second page is sent.
3. Press **Feeling hopeless (age 14)**, then **Send message**. The case is urgent because the writer is under 16.
4. Press **Exam stress**, then **Send message**. No staff queue: a breathing exercise, a journal and sleep tools are offered.
5. In the staff queue press **Acknowledge** on a case, then read the audit log.

## What it does

| Part | What happens |
|---|---|
| Message form | Takes a message, an age and an optional display name |
| Decision | Shows the level, the route and the rules that fired |
| Staff queue | Lists cases for staff, most urgent first, with a button to acknowledge |
| Health of the desk | Counts messages, repeats, pages and acknowledgements, with triage time |
| Audit log | Lists recent events for the cases |

The routes are a crisis hand-off in 5 minutes, a care navigator within the hour, a coach the next day and self-guided tools.

## Why it is built this way

- **Fixed rules decide the route.** The page lists the phrase rules that fired. A routine message over 280 characters, not counting spaces at either end, goes to a coach, and length is not listed as a reason. The limit: the rules match set phrases. "I want to die" matches none of them and goes to a coach for the next day.
- **Under 16 raises a high case to urgent.** The same words from an adult go to a care navigator. The limit: it does not change routine cases.
- **A repeated key returns the first case.** While that case is kept, a retry from the same session adds no second one. The limit: the page keeps its key until you pick an example, so an edited message sent after it returns the earlier case.
- **The audit log leaves out message text.** It records age, length and the rules. The limit: each case keeps a short excerpt of the message in memory, and the queue route returns them for cases that go to staff.

![The urgent case in the staff queue with the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/youth-support-triage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> T[Triage rules]
  S --> Q[(Queue and audit in memory)]
  S --> M[Health counters]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript run by Node, with the built-in `http` module |
| Page | React, bundled by esbuild |
| Data | In memory, one store for each session |
| Tests | The Node test runner, with `tsc` for type checks |

## Run it

Needs Node 22.18 or newer. The last command serves on port 8080 unless `PORT` is set.

```bash
npm install
npm run typecheck
npm test
npm run build:web
npm start
```

## Technical details

- **Routes:** `POST /api/messages`, `GET /api/queue`, `POST /api/queue/{id}/ack`, `/api/audit`, `/api/metrics`, `/metrics`, `/api/architecture` and `/health`.
- **Limits:** the server keeps 50 sessions and 200 cases in each. A dropped case also forgets its key.
- **Privacy:** there is no sign-in. Do not type real details into the demo.
- **Not included:** a database, a real pager and any clinical validation of the rules.
