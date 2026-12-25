# Customer ask to ERP workflow

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

A customer says in a few sentences how orders should be handled, and someone has to turn
that into rules and find what was left unsaid. This app does a first pass: it proposes the
rules, asks about some gaps, and tries the rules on eight sample orders.

There is no public demo at present; run it on your own machine. Every customer and order is
invented.

![Rules read from a customer request, with the sentence behind each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/headless-erp-workflow-scoper/docs/main.webp)

## Try it

Start the app as under Run it and open localhost:8080 in a browser.

1. Press **Wholesale credit hold and invoice sync**, then **Scope it**. Two rules appear, each with the sentence it came from.
2. The orders table shows SO-1001, SO-1003 and SO-1008 on hold for finance.
3. Press **Run query**, then **Approve first held order**. Press **Run query** again and SO-1001 is no longer on hold.
4. Press **Canadian orders and duties**, then **Scope it**. The rules now add a duties line, book a shipment and notify operations.
5. Open the **Eval** tab to see how well the text reader did on ten sample requests.

## Screens

| Screen | What it does |
|---|---|
| Walkthrough | Pick or type a request. Below it: the rules and where each came from, questions for the customer, the sample orders, a GraphQL query box, and a table that matches rules to four reusable modules where one fits |
| Eval | Precision, recall and F1 by action for the text reader, and five scripted model replies |

## How the AI is kept honest

A model is optional. On the page it needs `LLM_GATEWAY_URL` to point at a chat completions service and the model checkbox to be ticked.

- **The model adds to the text reader's rules.** A keyword reader in code makes rules first, and accepted model lines are added after them. Limit: the reader matches words, so "Do not notify anyone" still produces a notify rule.
- **Model lines are checked.** A line with an unknown trigger, action or action setting is listed as rejected with the reason. Limit: text without a `|` is skipped without being listed, and a channel or country the customer never mentioned can pass.
- **A threshold is compared with the request.** A total or day count from the model is compared with the digits written in the request, and a number that matches neither them nor a thousand times one is rejected. Limit: a value a thousand times too large passes, decimals such as "$1.5k" are misread, and it does not check whether the rule says over or under.
- **Some gaps become questions.** A rule that holds with no condition on the total, or adds duties with no country, gets a question; so does an invoice rule with no named accounting system. Limit: a sentence that produced no rule gets no question.

![Questions for the customer when a request leaves something out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/headless-erp-workflow-scoper/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> P[Keyword reader]
  S -.optional.-> M[Model service]
  M --> V[Line checks]
  P --> R[Rules in memory]
  V --> R
  R --> E[Rule engine on sample orders]
  S --> G[GraphQL schema] --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 20, Node's built-in HTTP server, plain browser JavaScript |
| API | graphql-js with a hand-written schema, plus JSON routes |
| Data | Sample orders in code, state in memory per session header, no database |
| AI | A chat completions service, if one is set, asked for at most 110 tokens at temperature 0 |
| Tests | Node's test runner over the reader, line checks, engine, GraphQL and HTTP |

## Run it

Needs Node 20 and npm.

```bash
npm ci
npm test
npm run eval
npm start            # http://localhost:8080
```

## Technical details

- **Vocabulary:** triggers `order.placed`, `order.shipped`, `invoice.overdue`; actions `hold_for_approval`, `post_invoice`, `add_line`, `notify`, `create_shipment`.
- **State:** rules and approvals are kept in memory under a session id that the page sends. Sessions idle for 30 minutes are dropped on a later API call, the first one created is dropped when there are too many, and a restart clears them.
- **Limits:** the page's request box holds 1,200 characters and a GraphQL query over 4,000 characters is refused.
- **Simplified:** duties are a flat 8%. Invoices, shipments and notices are only described on screen; no outside system is called for them.
- **Eval:** the parser scores an overall F1 of 0.917 on ten labelled requests, and the gate is 0.80. Two of the ten requests are missed, among them "Wholesale orders over 10k need finance sign off." The requests were written together with the reader, so this catches regressions and says little about new text.
- **API:** `GET /health`, `GET /api/state`, `POST /api/scope`, `POST /api/graphql`, `GET /api/eval`.
