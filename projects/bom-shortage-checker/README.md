# BOM shortage checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bom-shortage-checker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![NestJS](https://img.shields.io/badge/NestJS-10-E0234E?logo=nestjs&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

Can we build 500 of these boards? Paste an electronics parts
list the way people type it. The app matches the lines it can to parts, adds up stock across
suppliers and shows what is short and which substitutes its rules allow.

**Live demo: [bom-shortage-checker.demo.tanglement.ai](https://bom-shortage-checker.demo.tanglement.ai)**

All parts, makers and suppliers are invented.

![The sample board checked: 180 of 500 can be built](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bom-shortage-checker/docs/main.webp)

## Try it

1. A sample list is already checked: 180 of 500 boards can be built and three parts are short.
2. Line J1 reads "the usb type c socket for charging". Press **Ask the model**, then **Confirm** if a suggestion is offered. If the model is unavailable, press the **Use** button for the part you want.
3. Line C7 is one character away from two part numbers with different voltage ratings. It stays open until you choose.
4. Under **What stops the build**, press **Try anyway** on the 6.3 V capacitor. It is refused.
5. Press **Approve** on the three drop-in substitutes. The count reaches 500 of 500 and three events appear under **Approval events**.

## What it does

| Part | What it does |
|---|---|
| Bill of materials | The pasted list, the number of boards and the days until the parts are needed |
| Lines the rules will not guess | Open lines, with candidate parts and a model button where there are candidates |
| What stops the build | Short parts, restock timing and other parts with the reason each is allowed or blocked |
| Every line, and how it was matched | The matched part and the method used |
| Approval events | The latest recorded approvals |
| How often the matching rules are right | Results of the rules on a hand-labelled set |

## How the AI is kept honest

Rules do the matching first. The model is offered only for a line the rules leave open with candidates.

- **The model picks from a short list built by code.** Up to five parts are offered, and a letter is read from the start of the reply. A pick that contradicts the type, value, package, voltage or tolerance read from the line is rejected. Limit: a detail the parser does not read is not checked.
- **A suggestion waits for a click.** The model's pick is not applied by itself. Limit: the rules match some descriptions with no click.
- **A near-miss part number is left open.** This covers a line that is only a number of eight or more letters and digits, not in the catalog but one character from one that is. Limit: with extra words or a second wrong character, this rule may not apply.
- **Substitutes are decided by rules.** The server refuses a different footprint, value or pinout, a lower voltage rating, a looser tolerance and an end-of-life part. Limit: it does not check current rating, memory size or dielectric.
- **Shared stock is drawn down once.** Two lines that use one part share its supplier stock, and a substitute comes from the same pool.

![After approving the substitutes, with the approval events](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bom-shortage-checker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] -->|GraphQL| A[NestJS API]
  A --> R[Matching and stock rules]
  A --> D[(PostgreSQL: parts, offers, substitutions, outbox)]
  A -.open line, on click.-> M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Web | TypeScript, React 18, Material UI |
| API | NestJS with GraphQL at `/graphql` |
| Data | PostgreSQL through Knex |
| AI | A chat call, when configured, that asks for one letter |
| Tests | The Node test runner |

## Run it

Needs Node 22 and an empty PostgreSQL database.

```bash
cd projects/bom-shortage-checker
npm ci
npm test
npm run eval
npm run build
DATABASE_URL=postgres://... npm start   # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` before `npm start`. The request sends no key and no model name. The container image runs its own database when `DATABASE_URL` is not set.

## Technical details

| File | What it holds |
|---|---|
| `src/match.ts` | List parsing and matching rules |
| `src/plan.ts` | Demand, stock allocation, flags and substitution rules |
| `src/model.ts` | The model call and checks on its answer |
| `src/service.ts` | Approvals, sessions and the outbox |
| `src/eval.ts` | 21 labelled lines, including ones that must not be matched |

- **Events:** an approval and its outbox row are written in one transaction. No message broker reads them here.
- **Sessions:** approvals are kept under an id held in the browser's session storage. **Start over** removes them. A later approval removes ones over a day old, and approving an old one again drops it.
- **Privacy:** with a model, the open line, the candidate descriptions and the session id go to the endpoint.
- **Limits:** up to 60 lines, 1 to 100000 boards, 0 to 730 days. Very large counts can fail, and very long lists are cut or refused.
- **Model failures:** an error, an offline reply or no answer within 45 seconds is reported and you pick by hand.
- **Scope:** the catalog is small and hand-written. The labelled set says little about real parts lists.
