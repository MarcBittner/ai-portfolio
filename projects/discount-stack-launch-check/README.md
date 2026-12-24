# Discount Stack Launch Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://discount-stack-launch-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

An online shop launches a discount on Friday. It adds up with the subscription price and the
welcome code, and some orders sell below cost. Other buyers were promised the discount and
get nothing. This app is for the engineer who ships the discount function. It runs the
code over a week of carts before the launch, finds both kinds, and shows which change repairs them.

**Live demo: [discount-stack-launch-check-demo.tanglement.dev](https://discount-stack-launch-check-demo.tanglement.dev)**

The shop, its products, prices and carts are invented.

![The answer for the draft discount, with the carts that lose money or miss the offer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/discount-stack-launch-check/docs/screenshot.png)

## Try it

1. Read the answer at the top: 58 carts sell at a loss, and 57 of the 260 carts that qualify get less than the advert says. Under **Carts that go wrong**, press the first row. Three discounts take a $192.00 order down to $80.64, and the shop loses $8.00 on it.
2. Press **Go to the repairs**, then **Edit the code** beside *Survive a line that is not a product*. The 27 failing carts are gone. A bar at the bottom shows the new answer.
3. Press **Edit the code** beside *Count bags across the whole cart*. No cart misses the offer now, but 58 still lose money.
4. Untick **Combines with order codes (WELCOME20)**. The answer turns to *Yes*, with what the launch costs: $7,442.26 on these carts.
5. In **Other ways to run this offer**, press **Use** on another row, or change the code yourself and press **Run the changed code**.

## What it does

- **Carts that go wrong:** the same fault on the same goods is one row, with a receipt from list price to profit.
- **The offer:** the advertised terms, what the launch combines with, and what an order costs to send.
- **The function:** a Shopify discount function in JavaScript that you can edit and run.
- **Repairs:** three edits to the draft, each with its reason.
- **Other ways to run this offer:** the same code with lower discounts, with and without order codes and subscribers. Each row says whether it can go live.
- **Use your own carts:** paste a JSON list of carts in the shape of the function input.

## Why it is built this way

- **The code is run, not described.** The function runs in QuickJS, compiled to WebAssembly, once for each different cart and in a new context. A crash shows its message and line. The platform's own limits on instructions and size are not measured.
- **The advert is checked apart from the code.** What a cart was promised is worked out from the offer's terms alone. So a function that fails, counts bags the wrong way, or discounts a cart the offer is not for shows up as a fault.
- **Stacking follows both sides.** Two discounts add up only when each one allows the other. If not, the buyer gets the one that saves more. A line takes one product discount, the larger. Shipping discounts are not modelled.
- **A stuck function does not freeze the page.** It runs in a worker with a step limit and a memory limit, and the page ends the worker after 40 seconds.

![A receipt that shows three discounts on one order and the loss that is left](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/discount-stack-launch-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI] -->|static files| P[Page in React]
  P -->|code, carts, offer| W[Web worker]
  W --> Q[Function in QuickJS]
  Q -->|operations, checked| R[Pricing and stacking rules]
  R -->|losses, missed offers, options| P
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 19, Vite |
| Function sandbox | QuickJS through `quickjs-emscripten-core` |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest for the rules and the sandbox, pytest for the server |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn launchcheck.main:app --port 8080
```

## Technical details

- **Privacy:** the code and the carts stay in the browser tab, where a reload keeps them. The server only sends the page, with a Content-Security-Policy of `connect-src 'none'`.
- **Function shape:** the export is `cartLinesDiscountsGenerateRun`. Its answer is checked for known operations, targets that are in the cart, and values between 0 and 100 percent.
- **Costs:** profit is what the buyer pays, less goods, shipping and a card fee of 2.9% plus 30 cents. The cost of goods is never handed to the function.
- **Data:** 600 carts written out in groups in `web/src/sample.ts`. The tests compare the page's counts with those groups.
- **Limits:** 2,000 carts, two live codes that are fixed in the sample, one code on a cart. A cart with another code is priced without it, and the page says how many there are. Tax, returns and later subscription orders are left out.
- **Not included:** a connection to a shop, imports in the function code, and a guess at how many new buyers a launch brings.
