# Repair Parts Shortage Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://repair-parts-shortage-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Vehicle repair jobs often wait on parts. This app reads a parts list the way a
technician types it, shows how many vehicles can be finished from stock today, names the
parts holding the rest and offers substitutes for a person to approve.

**Live demo: [repair-parts-shortage-desk.demo.tanglement.ai](https://repair-parts-shortage-desk.demo.tanglement.ai)**

All parts, makers, suppliers and vehicles are invented.

![The sample queue with the number of vehicles that can be completed and the short parts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repair-parts-shortage-desk/docs/main.webp)

## Try it

1. Open the page. The sample queue reads 12 of 40 vehicles, with three parts short.
2. On PADS-X, written as "the pads for the big vans", press **Ask the model**. Read the suggestion and check it yourself before you press **Confirm**.
3. Under **3. What holds vehicles in the shop**, press **Try anyway** on an economy brake pad. It is refused with the reason.
4. Press **Approve** on each drop-in substitute. The count reaches 40 of 40. Lines still unmatched are not counted.

## What it does

| Part | What it does |
|---|---|
| Repair order parts list | A text box for the list, vehicle count and days until needed |
| Lines the rules will not guess | Candidate parts to pick from, and a model button where there are candidates |
| What holds vehicles in the shop | Shortages, restock times and substitutes with reasons |
| Every line | How each line was matched |
| Approval events | A record of approved substitutes |

## How the AI is kept honest

Rules match the lines first. The model is asked only when you press the button.

- **The model picks from a short list.** Code builds the list from the catalog.
- **Code checks the pick.** It is rejected if the rules read a different type, size or fit from the line, or a rating or grade that the pick falls below. A vague line states little, so a wrong pick can pass. A person still confirms it.
- **Substitutes follow written rules.** The server refuses one with a different type, fit, size or compatibility family, a lower rating or grade, or a discontinued status.

![A short part with its allowed and blocked substitutes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repair-parts-shortage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|GraphQL| N[NestJS server]
  N --> R[Matching and planning rules]
  N --> D[(PostgreSQL through Knex)]
  N -.on request.-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | React 18 and Material UI, bundled with esbuild |
| API | NestJS with GraphQL at `/graphql` |
| Database | PostgreSQL through Knex |
| Model | A gateway set by `LLM_GATEWAY_URL` |
| Tests | Node's built-in test runner |

## Run it

Needs Node.js 22 or newer. `npm start` also needs a PostgreSQL database.

```bash
cd projects/repair-parts-shortage-desk
npm ci
npm test
npm run eval
npm run build
export DATABASE_URL=postgres://user:password@localhost/parts
npm start
```

Then open port 8080 on your machine, or the port you set in `PORT`. The Dockerfile builds an image that runs its own PostgreSQL when no `DATABASE_URL` is set.

## Technical details

- **Eval:** 22 hand-labelled lines, including lines that must be left to a person. It scores the rules only, not the model.
- **Sample data:** the stock and catalog are small and written by hand.
- **Privacy:** there is no sign-in. When you ask the model, the line text goes to the gateway.
- **Data:** making an approval also clears records older than a day.
- **Events:** they are stored in an outbox table. No message broker runs here.
- **Not included:** real supplier feeds, ordering and user accounts.
