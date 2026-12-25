# Product Line Delivery Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://product-line-delivery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

An engineering leader with three product lines has to say whether each will make the
date schools need it. This app forecasts those dates and shows what a trade of scope or
people does, including to the line that lends them.

**Live demo: [product-line-delivery-desk-demo.tanglement.dev](https://product-line-delivery-desk-demo.tanglement.dev)**

All teams, milestones and numbers are invented.

![The milestone table with a trade-off being tried](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-line-delivery-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The winter screener is forecast 2 weeks late.
2. Untick **Spanish item bank**. The preview moves the screener to week 8, with no slack.
3. Set **Borrow engineers** to 2. The preview shows the screener on track and the spring courses slipping a week.
4. Press **Save decision** and read **Executive update**.

## What it does

| Part | What it does |
|---|---|
| Milestones | Needed-by week, forecast week and status for each of three milestones |
| Trade-off | Try deferring scope, borrowing engineers or adding partner engineers |
| Delivery and quality | Four measures per product line, the latest quarter against the first of four |
| AI-assisted development | Failure rate and cycle time of AI-assisted changes against the rest, by team |
| Executive update | A short text of risks, decisions, spend and the ask |

## Why it is built this way

- **A preview changes nothing.** The page asks the server to forecast a choice and shows the result. Only **Save decision** stores it.
- **The minimum release cannot be deferred.** Those boxes are disabled, and the server rejects a list of cuts that includes one. Which items count as minimum is fixed in the sample data.
- **A loan leaves the lender.** Borrowed engineers leave their line at once and count for the borrower from the third week. Their own line is forecast again without them.
- **The forecast is simple arithmetic.** It works through the remaining points at a weekly pace that depends on the line's people. It ignores holidays, dependencies and uneven work.
- **The update comes from the saved choices.** A fixed template fills it from the forecast and the budget. No model writes it.

![The executive update after a saved decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-line-delivery-desk/docs/after.webp)

A milestone is on track when it finishes before its needed-by week, at risk when it finishes in that week, and will miss when it finishes later.

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| S[Node HTTP server]
  S --> P[Forecast and budget]
  S --> M[Delivery measures]
  P --> D[Sample data]
  M --> D
  S --> V[(Saved decisions in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | Node's built-in `node:http` |
| Front end | React 18 built with Vite |
| Storage | In memory |
| Tests | Vitest |

## Run it

Needs Node.js (the Dockerfile uses 22).

```bash
cd projects/product-line-delivery-desk
npm install
npm test
npm run build
npm start
```

Then open port 8080 on your machine, or the port you set in `PORT`.

## Technical details

- **Choices offered:** borrow up to 4 engineers and add up to 6 partner engineers per milestone.
- **Ramp:** partner engineers you add count from the fourth week.
- **Budget:** partner engineers add cost and borrowing does not. The executive update says when saved choices go over the limit; saving is not blocked.
- **Data:** the delivery history is generated from a fixed seed.
- **Shared state:** saved decisions are shared by all visitors, so another visitor's choice may show when you arrive. A restart or **Reset sample data** clears them.
- **Privacy:** there is no sign-in.
- **Not included:** a connection to a tracker or a repository, and any language model.
