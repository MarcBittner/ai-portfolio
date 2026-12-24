# One ranked list for search work

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://search-work-ranking-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)

For the SEO lead of a health site and its shop. Each request promises more visits. This app estimates what each one should bring, puts them in one order, and shows what fits the hours of the month. Afterwards it checks whether finished work paid.

**Live demo: [search-work-ranking-desk-demo.tanglement.dev](https://search-work-ranking-desk-demo.tanglement.dev)**

The health brand, its two sites and all numbers are invented.

![The ranked list with the step-by-step count of one request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-work-ranking-desk/docs/screenshot.png)

## Try it

1. Press **1. Why 9,000 clicks is not 9,000**. The request promises 9,000 clicks a month. The panel expects 394, mostly because AI answers take the rest.
2. Press **2. Get a stopped title through**. The wording names a disease and a medicine. Replace it with `Berberine 500 mg capsules that support healthy metabolism` and press **Check wording**. The claims team must still sign it. The request joins the month, which is worth $969 more.
3. Press **3. Price a forced home page rebuild**, then **Force into this month**. It costs $5,496 a month and pushes out three jobs. Press **Let the ranking decide** to undo it.
4. Press **4. See if last month’s work paid**. "Rewrote 12 guide titles" shows 2,525 extra clicks, but 2,475 came from branded searches. Press **Count this result** on it and on "Refreshed the sleep guides". The magnesium product page comes into the month and the AI citation work goes out.
5. Under **The list**, open **Electrolyte collection dropped out of the index** and press **Write the ticket**. It states the expected gain, acceptance points and later check.

## Screens

| Screen | What it does |
|---|---|
| The list | Ranks requests, gives the reasons, and draws the line where the month is full |
| Request panel | Shows the count, the claims check, the searches, and whether AI Overviews, ChatGPT, Perplexity and Gemini cite the site |
| Results | Splits a change in clicks into branded searches, the market and the work itself |
| Data and rules | Takes your own search export, branded terms, visit values and cost of an hour |

## How the AI is kept honest

- **The model never ranks.** It only writes the "Why" and "Do" parts of a ticket. Estimates, ranks and acceptance points come from code. They rest on starting guesses until you count results.
- **Its text is checked.** Code throws it away if it leaves out a page address, uses digits that are not in the facts, promises a ranking or adds a disease claim. These are pattern checks, so still read it.
- **The screen says who wrote it.** Without a model, or when a check fails, fixed rules write the ticket and give the reason.
- **Forcing cannot pass the claims check.** A person may overrule the ranking, but stopped wording must be changed first. The check knows a fixed list of words only.
- **Estimates answer to results.** Each counted result changes the share of a calculated gain the app expects next time. Unclear results count too.

![A forced request with its price](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/search-work-ranking-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: React, keeps the list] -->|list, export, results| A[FastAPI]
  A --> E[Read the export] --> O[Count each request]
  C[Claims check] --> O
  R[Measure results] --> O
  O --> S[Choose the month with SciPy] --> B
  A --> T[Write the ticket] -.->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | TypeScript, React 18, Vite |
| Back end | Python 3.11, FastAPI, Pydantic |
| Choosing the month | The `milp` solver of SciPy |
| AI | An OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```sh
docker build -t search-work-ranking-desk .
docker run -p 8080:8080 search-work-ranking-desk
```

Then open `http://localhost:8080`. For model text, set `LLM_GATEWAY_URL` on the container, with `LLM_MODEL` and `LLM_API_KEY` if the address needs them.

## Technical details

- **Counting:** the normal click rate per position comes from the site's own non-branded searches. Thin data is pulled towards a starting curve. The curve, the AI answer effect and the first shares are guesses until your data corrects them. The value of a visit is yours to set.
- **Choosing:** the month is the set of jobs worth most, with the hours paid off over 12 months. It respects three teams' hours, work that must come first and one change per page.
- **Measuring:** changed pages are compared with untouched pages. An effect within the usual weekly swing is not called.
- **AI views:** only AI Overview views have a value. The other three are shown but not counted, because the export has no views for them.
- **Privacy:** the list and export stay in your browser. The server works on them and stores neither. A connected model receives the facts of the ticket you ask for.
- **Tests:** cases worked out by hand cover the kinds of work that earn clicks, the claims check and the results. The chosen month is compared with a full search over random lists.
- **Limits:** 40 requests, 20,000 rows and 1.5 MB per export. The claims check is not legal advice.
- **Not included:** sign-in, shared lists, crawling, and live connections to search or AI tracking tools.
