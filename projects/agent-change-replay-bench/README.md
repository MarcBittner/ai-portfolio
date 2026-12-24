# Agent Change Replay Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-change-replay-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PHP 8.3](https://img.shields.io/badge/PHP-8.3-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A coding agent says a change is finished and its tests are green. The engineer who signs it off
still has to know whether customers will see the right price. This app replays the change as
real visits would, shows which layer got it wrong, and separates defects from questions only the client can answer.

**Live demo: [agent-change-replay-bench-demo.tanglement.dev](https://agent-change-replay-bench-demo.tanglement.dev)**

The shop, its buyers and all prices are invented.

![Round 1 is refused: one buyer is shown another buyer's price](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-replay-bench/docs/screenshot.png)

## Try it

1. Open the page. It says **Do not merge round 1**: the agent's 5 tests pass, and 33 of 61 checks fail. Under **A buyer sees another buyer's price**, two pages stand side by side. Pine Street Dental sees $9.80, the price kept for Harbor Clinics, and should see $10.60.
2. Press **Send back to the agent**. With the recorded reply, round 2 fixes all three defects and shows two more, marked **First seen in this round**. One is a new mistake. The other was hidden by a date error in round 1.
3. Press **Send back to the agent** until no defect is left. The page then says to ask the client one thing: a contract price of $262.00 is above the sale price of $249.00, and nobody said which one counts.
4. Press **The contract price** and you get a merge note. Or press **The lower of the two**: the same code is now wrong and goes back once more.
5. Under **The change**, edit a file and press **Run the checks**. Or paste your own price table and press **Use these prices**.

## What it does

| Part | What it does |
|---|---|
| Verdict | Do not merge, does not run, ask the client, or can be merged |
| Defects | Each cause once, with the file to open and the checks it breaks |
| Replay | The rendered page at each visit, and the price at four points: PHP, GraphQL, page with an empty cache, page as served |
| Rounds | Every version of the change. Press one to go back to it |
| What the client agreed to | Three answers that decide what is right. Each can be **Not agreed yet** |
| The change | Five files to edit, or compare with the round before |
| The prices to test with | Contract and product tables, pasted or loaded as CSV |
| Every check | What happened, the agreed price and the price on the page |

## How the AI is kept honest

- **The change really runs.** The PHP runs on PHP 8.3 with SQLite, compiled to WebAssembly. The page component is rendered by React. Nothing is judged by reading the code.
- **The checks never look at the code.** They are built from the price tables and the client's answers: first and last days, quantity breaks, two buyers in a row, a price change, a contract ending overnight, an outage.
- **The layer is measured.** The same question is asked at four points. The first wrong answer names the layer. A slip in the PHP is named only if it predicts the very prices the code gave.
- **A guess is not a defect.** Where a rule is not agreed, the code is read under the answer it fits best. The page then shows what the agent chose and which prices depend on it.
- **A model's reply has to earn its place.** It may change four files, never the tests. It is replayed first and put aside unless more checks pass. Without a model, a recorded reply is used, and the round says so.

![Round 2: the page stays without a price after an outage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-replay-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  UI[Next.js screen] --> W
  subgraph W[Web worker in the browser]
    C[Checks from prices and answers] --> P[Page and page cache]
    P --> G[GraphQL] --> R[PHP 8.3] --> D[(SQLite)]
  end
  W --> J[Judge] --> UI
  UI -->|Send back to the agent| F[FastAPI] --> M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, Next.js 15 as a static export, React 19 |
| Change under test | Next.js page and route, GraphQL schema, PHP resolver, SQL |
| Runs it | php-wasm, graphql, Sucrase, react-dom/server |
| Server | Python 3.11, FastAPI |
| Tests | Vitest, pytest |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm run build && npm test && cd ..
pip install -e ".[dev]" && pytest -q
export LLM_GATEWAY_URL=...   # optional, an OpenAI-compatible address
python -m uvicorn replaybench.main:app --port 8080
```

## Technical details

- **Privacy:** code and prices stay in the browser tab. Only **Send back to the agent** with a model connected sends them out: the four files and the review. The server stores nothing, and visitors cannot see each other's work.
- **Page cache:** `unstable_cache` and `revalidateTag` are rebuilt in `web/bench/next-cache.ts`, because the real ones need a server. A test plays one story of ten visits against the installed Next.js package and expects the same answers.
- **Limits:** a run without progress for 10 seconds is stopped, and the next one gets a new worker. Tables take 40 contract lines and 20 products. Model calls are capped per hour (`MODEL_HOUR_CAP`).
- **Tests:** prices worked out by hand, planted mistakes in each layer, code that stops PHP, and all eight sets of client answers.
- **First visit:** about 4 MB is downloaded for PHP and SQLite.
- **Not included:** other features than contract prices, tax, currency, a link to a code host, MySQL. The GraphQL server is the JavaScript one, not a PHP library.
