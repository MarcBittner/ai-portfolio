# Search Request Ranking Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://search-request-ranking-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health site and its shop get more search requests than their teams have days for, and the loudest one often wins. This desk keeps one ranked list. It shows what each request should bring, what saying yes would push out, and whether finished work really paid off.

**Live demo: [search-request-ranking-desk-demo.tanglement.dev](https://search-request-ranking-desk-demo.tanglement.dev)**

The sites, pages and numbers are invented.

![The ranked list for the month, with an urgent request waiting to be ranked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-request-ranking-desk/docs/screenshot.png)

## Try it

1. Press **Rank this request** on the urgent home page request. It enters at number 11 of 13: 99.9% of those clicks already typed the brand name, and saying yes would cost $2,480 and push out the sugar-free electrolytes page.
2. Open **Rewrite the berberine product page**, held because its wording names a condition next to a product. Press **Suggest safer wording**, then **Use this wording**. It moves to number 1 and the month rises from $40,239 to $51,053.
3. Open **Did it work?** and find **Refresh of the hydration articles**. Visits fell 9%, yet the work itself brought 12% more, because similar untouched pages fell much further. Press **Use this result**.
4. The yellow box shows what that changed: refreshes now count for more, so the vitamin D3 article and the fasting guide review enter the month, and two other jobs leave.
5. Go back to **This month's list** and set **Developer days** to 4. The best set for the month changes again.

## Screens

| Screen | What it does |
|---|---|
| This month's list | The ranked list, team days, the working behind each number, the claims check, a Monday note and a handover with acceptance criteria |
| Did it work? | Splits a change in visits into brand searches, the market and the work itself |
| Data and rules | Your own search export, AI Overview tracker, requests, finished work, visit values and click rates |

## How the AI is kept honest

- **The ranking uses no model.** Forecasts, the choice of work and the reading of results are fixed rules, shown under each request.
- **A model only rewords a headline.** Its answer goes through the same claims check as a person's text. It is dropped if it names a condition beside a product, loses the subject or runs too long.
- **The page says who wrote it.** Without a model, or when its answer is dropped, a fixed rule writes the headline and the screen gives the reason.
- **Weak results count too.** A result within normal wobble still corrects the forecast. Leaving it out would make later forecasts too good.
- **One result cannot turn the list over by itself.** The starting success share weighs as much as two past results.

![A finished change split into brand searches, the market and the work itself](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-request-ranking-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Search export, AI Overview tracker, requests, finished work] --> P[Row checks]
  subgraph Browser
    P --> G[Forecast per search] --> K[Best set within team days] --> L[Ranked list]
    C[Claims check] --> K
    R[Result reading] -->|success share| G
  end
  C <-->|one headline| A[FastAPI] <-->|optional| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI: serves the page, passes one headline to a model |
| AI | Any OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
docker build -t search-request-ranking-desk .
docker run -p 8080:8080 search-request-ranking-desk   # add -e LLM_GATEWAY_URL=... for a model
```

## Technical details

- **Choosing the month:** `web/src/engine/plan.ts` finds the most valuable set within three teams' half days exactly, not by taking the first that fits. The cost of a yes is the difference between two such sets.
- **Forecast:** seven kinds of work, each with its own rule in `forecast.ts`. Brand searches are left out, a gain on the same search and page is credited once, and a new page is refused if one already ranks in the top 20.
- **Small jobs:** jobs of the same kind under a set value are batched, saving half a day for each after the first.
- **Results:** changed pages are compared with untouched pages, with at least 4 weeks on each side. The three parts always add up to the total.
- **Privacy:** data stays in the visitor's browser, so visitors never see each other's. Only a headline sent with **Suggest safer wording** reaches the server, which does not store it.
- **Limits:** 40 requests, 20,000 search rows, 30 days per team. The starting click rates, success shares and visit values are assumptions, not measurements. Season is seen only through the comparison pages.
- **Claims check:** a word list for a first sort, in English. It is not legal advice.
- **Not included:** live connections to search or analytics tools, crawling, sign-in, sharing a list between people.
