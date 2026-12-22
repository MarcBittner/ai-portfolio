# product-line-delivery-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://product-line-delivery-desk-demo.tanglement.dev

![delivery desk with three product line milestones](docs/screenshot.png)

An engineering leader at an education software company runs several product lines, and schools work to fixed dates. This desk shows which milestones will miss those dates, what deferring scope or moving people would do, and what to tell the executive team. It also shows delivery and quality for each line and where AI-assisted work needs coaching. All data is invented.

## Try it

1. Press **Reset sample data**. **Winter benchmark screener** reads *week 10, will miss*.
2. Under **Scope**, untick **Spanish item bank**. The forecast moves to *Week 8, at risk*.
3. Set **Borrow engineers** to 2 and **Borrow from** to **Instructional services**. The forecast reads *Week 7, on track*, and a side effect says tutor booking slips from week 8 to week 9.
4. Press **Save decision**. **Executive update** now lists the deferral, the people moved, spend against budget and what is being asked for.
5. Look at **AI-assisted development by team**. The **Screeners** row is highlighted: its AI-assisted changes fail more often than its other changes.

## Why it is built this way

- Cycle time, predictability, change failure rate and escaped defects are computed from individual change, sprint and defect records, so a number can be traced to what produced it.
- A trade-off is previewed before it is saved, and shows the other milestones it moves. Borrowed people are not free.
- The server refuses to defer anything in the minimum release, including the accessibility work. The greyed checkbox is only a convenience.
- The executive update is written by fixed rules from the same figures on screen, so it cannot claim something the data does not show.

## Technical details

- TypeScript throughout: a Node 22 HTTP server with a small JSON API, and a React 18 page built with Vite.
- The forecast adds up each line's weekly capacity. Borrowed engineers start counting in week 3 and new partner engineers in week 4.
- One Docker image with no database. Saved decisions are held in memory, shared by visitors and cleared on restart.
- Tests: Vitest covers the metrics, the trade-off rules, the update text and the API. CI also type-checks and builds.
- Not included: sign-in, imports from a real tracker or deploy pipeline, forecasts with uncertainty ranges.

```sh
docker build -t product-line-delivery-desk . && docker run -p 8080:8080 product-line-delivery-desk
```
