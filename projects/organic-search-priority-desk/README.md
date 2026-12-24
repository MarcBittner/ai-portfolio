# Organic Search Priority Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://organic-search-priority-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health site loses visitors from Google while the total still looks fine. The usual answer is
to rewrite the pages that fell, even when an AI answer took the click and a rewrite cannot help.
This desk finds the real cause for each page, keeps one ranked list of work, and checks later whether the work paid off.

**Live demo: [organic-search-priority-desk-demo.tanglement.dev](https://organic-search-priority-desk-demo.tanglement.dev)**

The brand, pages, searches and numbers are invented.

![The ranked list with the causes of the click loss](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/organic-search-priority-desk/docs/screenshot.png)

## Try it

1. Read the headline: clicks are up 5%, non-branded clicks are down 25%. Under **Rank a request**, a rewrite of the fasting guide is filled in. Press **Rank it**. The verdict is **No search effect**: the position held, and a new AI answer took 6,763 clicks. The button **Show what helps this page** opens the better work with its brief.
2. Follow the link **held by claims** and open **New title and description: magnesium glycinate**. Its wording names diseases on a product page. Press **Use "Supports restful sleep..."**, then **Check and re-rank**. It becomes number 2, and three small title jobs lose their hours.
3. Under **Hours this month**, set **Development** to 8 and press Enter. Three citation jobs wait, and a content refresh takes the free writing hours.
4. Press **Commit this plan**, then **Load the sample results**. The keto food list refresh looks like a 31% win. Pages nobody touched moved 31% too, so the verdict is **No effect**.
5. Press **Start next month with these results**. Refresh forecasts now use a 26% success rate instead of 35%, and the failed job is not offered again.

## Screens

| Screen | What it does |
|---|---|
| Ranked list | Causes of the loss, work in order, hours per team, claims check, briefs with acceptance criteria, the Monday readout |
| Results | Frozen forecasts, then a verdict for each piece of work and new success rates |
| Your data | Paste or load your own exports, and change every assumption |

## How the AI is kept honest

- **The model never ranks.** Causes, forecasts, ranks and verdicts are fixed rules in the browser. A model only writes the Monday readout.
- **Every number is checked.** A draft with a number that is not in the facts is refused, and so is one that turns the non-branded trend around.
- **No work goes missing.** The draft must name each committed rank and no other. A health claim that is not in the facts also refuses it.
- **It works without a model.** A plain text from fixed rules takes over, and the screen says which one you read and why.

![Verdicts against pages nobody touched](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/organic-search-priority-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  E[Search Console, AI answer and revenue exports] --> C[Causes per page and search]
  subgraph Browser
    C --> W[Work and forecasts] --> P[Claims check, hours, one list]
    P --> R[Verdict against untouched pages]
    R -->|new success rates| W
  end
  P -->|totals and titles only| A[FastAPI readout]
  A --> M[Language model]
  M --> K[Checks] --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, httpx |
| Data | None on the server. State stays in the browser tab |
| AI | Any OpenAI-compatible address |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t organic-search-priority-desk .
docker run -p 8080:8080 organic-search-priority-desk
# optional: -e LLM_GATEWAY_URL=... -e LLM_MODEL=... -e LLM_API_KEY=...
```

## Technical details

- **Causes:** each search on each page is split into demand, position, AI answer and click rate. The parts add up to the real change. The click curve is fitted to the site's own rows, or a standard one is used when there are too few.
- **Rank:** value divided by the share of the month's hours the work uses. One change per page, so results can be told apart. Quick jobs under a set value go into one batch.
- **Verdict:** clicks are compared with the middle of the untouched pages in the same part of the site. A change inside normal variation is not called a win. Fewer than three such pages means no verdict.
- **Assumptions:** starting success rates, click values, the value of a citation and the extra clicks for a cited page are guesses you can edit. AI assistants publish no search volumes, so Google searches stand in for them.
- **Privacy:** pasted rows stay in the tab's session storage and are never sent. The readout sends totals, work titles and forecasts.
- **Limits:** 100,000 rows per export, 60 model calls an hour for all visitors. The claims check is a word list for sorting work, not legal advice.
- **Not included:** connections to Search Console or a rank tracker, crawling, Core Web Vitals data, sign-in.
- **Tests:** rules are tested against cases worked out by hand, and the main steps above are tested on the sample data.
