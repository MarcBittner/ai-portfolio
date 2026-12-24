# Agent Change Counterexample Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-change-counterexample-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A coding agent delivers a change and its own tests pass. The engineer who signs it off must
find what those tests missed, before the client does. This app runs the change on 300 awkward order
lists, finds the smallest one that breaks an agreed rule, and shows what makes it break.

**Live demo: [agent-change-counterexample-desk-demo.tanglement.dev](https://agent-change-counterexample-desk-demo.tanglement.dev)**

The client, companies, orders and attempts are invented.

![A change with passing tests, stopped by one agreed rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-counterexample-desk/docs/screenshot.png)

## Try it

1. **Attempt 1** is an order history for a buyer portal. The agent's own tests read 5 of 5 pass.
2. Press **Check against the client's rules**. The verdict is **Do not merge**: the buyer pages to the end and never sees order 1. Two orders share one second. One second between them, and it passes.
3. Press "Open attempt 2, the agent's answer" and check again. Its tests read 6 of 6 pass, and the lost order is back, but page 2 shows an order of another company. The marked lines show an `OR` without brackets.
4. Press "Open attempt 3, the agent's answer" and check again. The verdict: **No rule broken**.
5. Under **Total to the cent**, set **Round** to **once on the order** and check again. The same code is now wrong by one cent, because the agreement changed.

## What it does

| Part | What it does |
|---|---|
| Smallest case | The orders, the pages the buyer got, the SQL that ran and its line in the file |
| Change one thing and run it again | One difference at a time, rerun |
| Comment for the agent, note for the client | Written from the case, ready to copy |
| Files | The PHP change and its tests, to edit or paste over |
| What the agent's tests tried, and what this check tried | Seven awkward situations, counted in both |
| Try your own orders | Paste order lines or choose a CSV file, up to 200 orders |
| Who checks the checker? | Ten versions of the file, eight with a planted fault |

**Keep this case as a test** adds it to the tests and runs them. **Download review record** saves the decision with the file's fingerprint.

## How the AI is kept honest

- **The code runs; nobody guesses.** The PHP file answers GraphQL queries from a small SQLite database in memory. The rules see only the answers and the SQL. A fault that needs another database or heavy load stays unseen.
- **A model's repair is only a suggestion.** **Ask a model to repair it** opens the answer as a new version. The page runs the tests and the rules on it and says if it was refused. A person still has to read it.
- **Without a model it says so.** The rule-based comment for the agent stands, and the page names the reason. It explains the fault and repairs nothing.
- **A verdict belongs to one text.** Change a character or a rule, and the page reads **Changed since the last check**. A reload clears both.
- **The checker takes an exam.** It must clear two correct versions, written differently, and catch eight wrong ones. Other kinds of fault are outside the exam.

![The smallest case that leaks an order, and what makes it pass](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-counterexample-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Next.js page] --> S[Search: make order lists, judge, shrink]
  S -->|batches of cases| W[Web worker: PHP in WebAssembly]
  W --> G[graphql-php] --> C[The change under review] --> D[(SQLite in memory)]
  W -->|answers and SQL log| S
  P -->|file and comment| F[FastAPI] --> M[Model, if one is connected]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, Next.js 15 static export, React 19, CodeMirror 6 |
| Change under review | PHP, webonyx/graphql-php, PDO with SQLite |
| PHP in the browser | `@php-wasm/web-8-3` in a web worker |
| Server | Python 3.11, FastAPI |
| Tests | Vitest, PHPUnit, pytest |

## Run it

Needs PHP 8.3 with `pdo_sqlite`, Composer, Node 22 and Python 3.11.

```bash
cd web
npm ci
npm run php
npm run build
npm test
npm run test:php
cd ..
pip install -e ".[dev]"
pytest -q
WEB_DIST=web/out python -m uvicorn changedesk.main:app --port 8080
```

The `php` script lets Composer fetch the GraphQL library.

## Technical details

- **Privacy:** code, tests and orders stay in the browser tab. Only **Ask a model to repair it** sends the file and the comment out; the server stores neither.
- **Limits:** the change is one file with the class `OrderHistory` and this small schema. A job longer than 10 seconds is stopped. The first visit loads about 6 MB.
- **Model:** `LLM_GATEWAY_URL` names an OpenAI-compatible gateway that needs no key, `LLM_MODEL` the model. Calls stop at 10 an hour for each visitor and `LLM_DAY_CAP` a day.
- **Data:** each check makes 300 order lists from a fixed seed, so a result can be repeated.
- **Tests:** hand-worked cases for the rules, and PHP in WebAssembly compared with PHP on the command line.
- **Not proof:** a pass means the lists tried broke no rule.
- **Not included:** a link to a code host, sign-in, other schemas or databases.
