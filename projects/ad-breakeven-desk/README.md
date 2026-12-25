# Ad breakeven desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-breakeven-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A merchant who sells straight from ads needs to know which ads make money and which should
stop. This desk drafts ad copy from a product sheet, blocks lines that break its claim rules
and judges each ad against the real margin on an order.

**Live demo: [ad-breakeven-desk-demo.tanglement.dev](https://ad-breakeven-desk-demo.tanglement.dev)**

The product is invented, and the ad results come from a simulator.

![The offer and breakeven cost above the ads on test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-breakeven-desk/docs/main.webp)

## Try it

1. Look at ads A6 and A7, which are blocked with the words that broke a rule. Press **Rewrite blocked drafts**.
2. Press **Run 5 days**. Each ad gets spend, orders, cost per order and a call. A3 reads scale, and A1 and A5 read stop.
3. Press **Write next batch from winners**, then **Run 5 days** again. A new ad from the winning angle joins the table.
4. Change **Price ($)** to 29. The breakeven cost per order falls from $28.27 to $18.60 and the calls are judged again.
5. Under the last heading, press **Check line** on the sample text to see each rule it breaks.

## What it does

| Part | What it does |
|---|---|
| Offer | Price, costs and upsell, with the breakeven cost per order |
| Ads on test | Each ad's copy, spend, orders, cost range, profit and call |
| Check your own line | Runs the claim rules on a headline and ad text you type |

## Why it is built this way

- **Ads are judged against margin.** Breakeven counts product cost, shipping, card fee and expected upsell, so revenue alone does not make a winner. The upsell rate is your estimate.
- **A call waits for enough data.** Scale needs the whole cost range under breakeven, and stop needs it above. The range is a 90 percent Wilson interval, and checking it daily makes early calls less reliable than that.
- **Claim checks are rules in code.** The same line gets the same answer, with the reason. Rules match fixed words and figures, so a claim worded another way passes.
- **A blocked ad does not spend.** The server checks the copy again before each simulated day. It trusts the results the page sends back.
- **The writer uses prepared lines.** Rewrites and new ads come from lines written against the product sheet. Two first drafts break the rules on purpose. There is no language model here.

![Ads marked scale, stop and keep testing after five simulated days](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-breakeven-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|offer, ads, results| S[Node server]
  S --> C[Claim rules]
  S --> M[Margin and Wilson range]
  S --> T[Seeded simulator]
  S --> W[Prepared copy]
  S --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 22, built-in HTTP server |
| Page | React 18, bundled with esbuild |
| Data | The page sends what a request needs, and the server keeps no copy |
| Tests | Node's test runner through tsx |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run typecheck
npm run build
npm start    # http://localhost:8080
```

## Technical details

- **Simulator:** each angle has a hidden order rate and each day is seeded, so the same run repeats. The judging code does not read the rates.
- **Spend:** each ad that is not blocked or stopped spends $120 a day.
- **Claim rules:** health claims, promised results, unproven authority, remarks about the reader, figures not on the product sheet, a wrong discount and length limits.
- **Limits:** no live ad account, images or saved history.
