# A calm swap request between two co-parents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://parenting-swap-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

Parents who live apart often arrange a changed night by text, and the request gets buried
under a complaint. This desk turns the message into a short request, checks it against a
parenting plan, and puts it in front of the other parent to accept or decline.

**Live demo: [parenting-swap-desk.demo.tanglement.ai](https://parenting-swap-desk.demo.tanglement.ai)**

The family, the plan, the messages and the ticket counts are invented.

![A drafted swap request with its checks beside the shared calendar](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parenting-swap-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Draft swap request**. The sample message includes a complaint about lateness. The note to Sam asks for Friday, Jan 8 and offers Wednesday, Jan 13.
2. Under **Night Dana needs covered**, pick Sat, Jan 23. A red line says it is Noor's birthday and **Send to Sam** is greyed out. Pick Fri, Jan 8 again.
3. Add the words "as usual" to the end of **Note to Sam** and click outside the box. The note is blocked. Delete the words and click outside again.
4. Press **Send to Sam**, then **Accept** in the inbox. The calendar changes and the record lists both steps.
5. Open **Release check**. The first prototype is blocked and the current reader passes, with each test message shown.

## What it does

| Tab | What it does |
|---|---|
| Swap request | The message, the draft and its checks, the inbox, the calendar and the record |
| Release check | Scores the built-in reader on 24 invented messages against fixed bars |
| Pilot scorecard | Invented ticket counts, and recent sends and answers against target bars |

## How the AI is kept honest

- **The model picks dates and a reason, nothing else is used.** A date the app's date patterns do not find in the message, or one date for both nights, throws the answer away. A reason outside the fixed list is dropped. It can still pick the wrong night among those mentioned.
- **Code writes the drafted note.** The note is built from the two dates and the reason. Dana can edit it before sending, so the words Sam gets need not be the code's.
- **The server checks again.** The plan rules run when a request is sent and again when it is accepted, so a greyed out button is not the guard. There is no sign-in, so anyone can send or answer.
- **The screen says who read the message.** With no model, or when its answer is rejected or fails, a rule-based reader is used and the draft says so.

![The release check comparing the first prototype with the current reader](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/parenting-swap-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S -.optional.-> M[Model endpoint]
  S --> R[Rule-based reader]
  S --> P[Plan checks]
  S --> C[(Calendar and requests in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node's HTTP server, no web framework |
| Page | React 18, built with Vite |
| Model | Off unless `LLM_GATEWAY_URL` is set |
| Tests | Vitest |

## Run it

Needs Node. The container image uses Node 22.

```bash
cd projects/parenting-swap-desk
npm ci
npm run build
npm test
npm run eval
npm start   # http://localhost:8080
```

## Technical details

- **Plan checks:** the night must be your own and at least three days ahead, Noor's birthday cannot be swapped, and a night offered back from the calendar must be the other parent's. Offering no night is a warning.
- **Release bars:** fixed limits that score the two dates, not the reason. The messages were used to build the reader, so this catches regressions and does not measure accuracy. The model is not scored.
- **Privacy:** with a model set, the message, complaint included, is sent to that endpoint.
- **Dates:** the reader looks for forms such as "Jan 8", "1/19", weekdays, "the 13th" and "tomorrow". Today is fixed at January 4, 2027, and the calendar covers 28 days.
- **State:** in memory, shared by visitors and lost on restart.
- **Tests:** they include the schedule, plan rules, a rejected model date, the release bars and the send and accept flow.
- **Not included:** sign-in, notifications, a mobile app and holiday rules beyond fixed dates.
