# Agent Change Counterexample Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-change-counterexample-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PHP 8.3](https://img.shields.io/badge/PHP-8.3-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A coding agent delivers a change and its own tests pass. The engineer who signs it off still has
to find what those tests missed, before the client does. This app runs the change on hundreds of
awkward order lists, finds the smallest one that breaks an agreed rule, and shows what makes it break.

**Live demo: [agent-change-counterexample-desk-demo.tanglement.dev](https://agent-change-counterexample-desk-demo.tanglement.dev)**

The client, the companies, the orders and the agent's attempts are invented.

![A change with passing tests, stopped by one agreed rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-counterexample-desk/docs/screenshot.png)

## Try it

1. Open the page. **Attempt 1** is an order history for a buyer portal, and the agent's own tests read **5 of 5 pass**.
2. Press **Check against the client's rules**. The verdict is **Do not merge**: the buyer pages to the end and never sees order 1. Two orders share one second. Put one second between them and it passes.
3. Press **Open attempt 2, the agent's answer**, then check again. Its tests read **6 of 6 pass**, and the lost order is back. But page 2 now shows an order of another company. The marked lines show why: an `OR` without brackets.
4. Press **Open attempt 3, the agent's answer** and check again. The verdict is **No rule broken**.
5. Under **Total to the cent**, set **Round** to **once on the order** and check again. The same code is now wrong by one cent, because the agreement changed.

## What it does

| Part | What it does |
|---|---|
| Verdict | The agent's own tests beside the five agreed rules |
| Smallest case | The orders, the pages the buyer got, the SQL that ran and its line in the file |
| Change one thing and run it again | Reruns the case with one difference at a time |
| Comment for the agent, note for the client | Both written from the case, ready to copy |
| Files | The PHP change and its tests. Edit them or paste your own version |
| What the agent's tests never tried | Seven awkward situations, counted in the tests and in the check |
| Try your own orders | Paste order lines or choose a CSV file |
| Who checks the checker? | Ten versions of the file, eight with a planted fault |

**Keep this case as a test** adds the case to the test file and runs it. **Download review record** saves the decision with a fingerprint of the exact file.

## How the AI is kept honest

- **The code runs; nobody guesses.** The PHP file answers real GraphQL queries from a real SQLite database. The rules look only at the answers and the SQL, never at the code.
- **A model's repair is only a suggestion.** **Ask a model to repair it** opens the answer as a new version. The page runs the tests and all five rules on it and says whether it was refused.
- **Without a model it says so.** The rule-based comment for the agent stands, and the page names the reason.
- **A verdict belongs to one text.** Change a character or a rule, and the page reads **Changed since the last check**.
- **The checker takes an exam.** It must clear two correct versions, written differently, and catch eight wrong ones.

![The smallest case that leaks an order, and what makes it pass](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-counterexample-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Next.js page] --> S[Search: make order lists, judge, shrink]
  S -->|batches of cases| W[Web worker: PHP 8.3 in WebAssembly]
  W --> G[graphql-php] --> C[The change under review] --> D[(SQLite in memory)]
  W -->|answers and SQL log| S
  P -->|file and comment| F[FastAPI] --> M[Model, if one is connected]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, Next.js 15 static export, React 19, CodeMirror 6 |
| Change under review | PHP 8.3, webonyx/graphql-php, PDO with SQLite |
| PHP in the browser | `@php-wasm/web-8-3` in a web worker |
| Server | Python 3.11, FastAPI |
| Tests | Vitest, PHPUnit, pytest |

## Run it

Needs PHP 8.3 with `pdo_sqlite`, Composer, Node 22 and Python 3.11.

```bash
(cd php && composer install && vendor/bin/phpunit)
(cd web && npm ci && npm run build && npm test)
pip install -e ".[dev]" && pytest -q
WEB_DIST=web/out python -m uvicorn changedesk.main:app --port 8080
```

## Technical details

- **Privacy:** code, tests and orders stay in the browser tab. Only **Ask a model to repair it** sends the file and the comment to the server, which stores neither.
- **Limits:** the change must be one file with the class `OrderHistory` and this small schema. A change that runs longer than 10 seconds is stopped and PHP starts again. The first visit downloads about 6 MB.
- **Model:** `LLM_GATEWAY_URL` names an OpenAI-compatible address. Calls are capped at 10 an hour for each visitor and at `LLM_DAY_CAP` a day.
- **Data:** each check makes 300 order lists from a fixed seed, so a result can be repeated. **Try 300 others** takes the next seed.
- **Tests:** hand-worked cases for every rule, the smallest cases for each attempt, and a comparison of PHP in WebAssembly with PHP on the command line.
- **Not proof:** a pass means no broken rule was found in the lists tried. Code written to cheat the checker is out of scope.
- **Not included:** a link to a code host, sign-in, other schemas, or a database other than SQLite.
