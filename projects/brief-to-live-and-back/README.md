# Brief to Live, and Back

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://brief-to-live-and-back-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

For the engineer who builds a founder's ideas. This app turns a few lines into a live page that
takes orders. When the idea does not land, it takes the page down, returns the money and erases
the customers who did not ask to stay.

**Live demo: [brief-to-live-and-back-demo.tanglement.dev](https://brief-to-live-and-back-demo.tanglement.dev)**

People, products, payments and the connected systems are invented.

![A six-line brief on the left and the finished page in a phone on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brief-to-live-and-back/docs/screenshot.png)

## Try it

1. Change a word in **The brief** and watch the page change. Each line shows where it goes. "Get their phone numbers too" stays off the page and becomes a question.
2. Answer **What the brief does not say**: type `2000` and press **Set the number**, choose **Today**, then **Leave it out**. Press **Put it live**. The page now has its own address.
3. Press **Take the CRM down**, then **Send 60 buyers**. 56 orders go through, although some people press twice. The CRM has 0 records and 56 waiting. Press **Bring the CRM back**: it gets each one once.
4. Press **Take this idea down**, read what will happen, and press **Take it down now**. 55 refunds go out. One bounces, because that card is closed.
5. One person is still owed $38. Type a reference in **Payment reference** and press **Paid another way**. Now the last person is told and erased, and the idea is closed.

## What it does

| Part | What it does |
|---|---|
| Brief | The brief, what each line is used for, the open questions, and the page beside it on a phone or a desktop |
| Live | Orders, what each system was sent, and the plan for taking the idea down |
| Take this idea down | Who has the money back, who is still owed, and what each system still holds |

## How the AI is kept honest

- **The AI writes words, not facts.** Price, stock and dates are read by fixed rules. Copy with a number, month or weekday that is not in the brief is thrown out. A vague "soon" can pass.
- **It does not see the founder's notes.** The model gets the lines meant for the page, the price, the extra and the date. An oddly worded note can still be taken for page text, so the screen shows where each line went.
- **Claims are checked against a list.** Words such as "proven" or "best" are refused unless the brief has them. A claim in other words can pass, so a person reads the preview.
- **The screen says whose words they are.** Without a model, or when its copy is refused, the page uses the brief's own words and gives the reason.

![The idea taken down: one buyer is still owed $38, 55 refunds are sent and 55 orders are erased](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/brief-to-live-and-back/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  V[Visitor] -->|plain form| H[Hono server]
  D[Desk in React] --> H
  H --> E[engine.ts: orders, tasks, refunds]
  E --> S[(SQLite)]
  E -->|one task per system| X[Payments, CRM, email, warehouse stand-ins]
  X -->|signed confirmation| E
  H -->|public lines of the brief| M[Language model, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Desk | TypeScript, React, Vite |
| Public page | React rendered on the server to plain HTML, no script |
| Server | Node.js, Hono, Zod |
| Data | SQLite through `node:sqlite` |
| Tests | Vitest |

## Run it

Needs Node 22.13 or newer.

```bash
npm ci
npm test
npm run build
npm start
```

Then open `http://localhost:8080`.

## Technical details

- **Orders:** the place is taken before the card is touched, so the last one is not sold twice. The form carries a key, and the same key is one order.
- **Confirmations:** payment events are signed, can come twice and can come late. A payment confirmed after the idea was dropped goes straight back.
- **Other systems:** each order leaves one task per system in the database. A failed task is asked again after 1, 2, 4 and then 8 seconds, in order, with the same key.
- **Taking down:** money first, then the email, then the erasing. A refund that bounces stops the erasing for that person only. A restart goes on where it stopped, if the disk is kept.
- **Privacy:** one table in `src/shared/types.ts` lists the fields each system may get, and other fields are dropped. The warehouse gets a code made with a key per idea, and the key is destroyed at the end. The card processor keeps its own records.
- **Page weight:** the server compresses the page and its styles. The desk adds up those two and the two fonts.
- **Settings:** `LLM_GATEWAY_URL` is an OpenAI-compatible address. `LLM_MODEL` and `LLM_API_KEY` are optional. `DATA_DIR` moves the database.
- **Data:** each browser has its own desk, and the 80 latest are kept. A page takes at most 1,000 orders.
- **Limits:** the four systems are stand-ins inside the server. Card fees are counted as 2.9% and 30 cents. The brief is read in English, and fits things that ship or a waiting list, not events.
- **Not included:** sign-in, real card or email providers, shipping, tax and images.
