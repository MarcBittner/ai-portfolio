# PR Review and Mentoring Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pr-review-mentoring-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A senior engineer reviewing a junior's change wants them to learn, not only to fix.
This app flags risky lines, asks for a written explanation of each serious one before
approval, and then keeps a short record of the design decision.

**Live demo: [pr-review-mentoring-desk-demo.tanglement.dev](https://pr-review-mentoring-desk-demo.tanglement.dev)**

The sample code and people are invented.

![A review with its findings, each with advice and a comment box](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pr-review-mentoring-desk/docs/main.webp)

## Try it

1. Press the button "Load: Add session reminder endpoint", then **Run review**. The page shows 8 findings, 7 of which need an answer.
2. Press **Approve** straight away. It is refused, and the unanswered findings are listed by id.
3. Write a comment under each blocker and major finding and press **Add comment**. A comment under 10 characters is refused.
4. Press **Approve** again. A design record form appears, already filled in. Press **Save and accept**.
5. Press "Load: Validate and test the reminder window", then **Run review**, to see a change with no findings.

## What it does

| Part | What it does |
|---|---|
| Pull request | Takes a title and a unified diff, or one of two samples |
| Review | Lists findings with file, line, severity and advice |
| Mentoring comments | One box under each unanswered blocker or major finding |
| Design decision | A form with title, context, decision, alternatives and consequences |

## Why it is built this way

- **Approval asks for explanations.** The server refuses an approval while a blocker or major finding has no comment. It counts characters, not quality: 10 letters are enough.
- **The checks are fixed rules.** Six patterns look at added lines. A risk written another way can be missed, and a harmless line can be flagged.
- **Input is checked.** `/api/reviews` answers a missing title with an HTTP 400 naming the field, and so does a short comment. A blocked approval gets a 409 listing the open findings.
- **The record is checked for length.** Each of the five fields needs at least 10 characters.

![The approved review with the design record form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pr-review-mentoring-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| A[Express API]
  W[Webhook caller] --> A
  A --> N[Rule analyzer]
  A --> M[(In-memory reviews and records)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | JavaScript |
| Front end | React 18 built with Vite |
| Server | Express on Node.js |
| Storage | In memory |
| Model | None |
| Tests | Node's built-in test runner |

## Run it

Needs Node.js. The Dockerfile uses 20.

```bash
cd projects/pr-review-mentoring-desk
npm install
npm test
npm run build
npm start
```

Then open port 8080 on your machine, or the port you set in `PORT`.

## Technical details

- **Rules include:** SQL built by joining strings, a credential in the source, personal data in a console log, a request body field used directly and a promise chain without a catch on the same line.
- **API:** reviews, comments, decisions and design records under `/api`, with a short OpenAPI summary at `/api/openapi.json`.
- **Webhook:** `/api/webhooks/pull-request` takes `opened` and `synchronize` events that carry a title and a diff. It does not check a signature.
- **Privacy:** there is no sign-in, so anyone who reaches the server can list reviews and records.
- **Data:** a restart empties everything. Request bodies are limited to 200kb.
- **Limits:** the API accepts a design record without an approved review. The page only offers the form after approval.
- **Not included:** a database, a connection to a code host, and any language model.
