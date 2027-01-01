# Which trends are worth making a toy for

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trend-toy-shelf-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude Sonnet](https://img.shields.io/badge/Claude-Sonnet-D97757)

Whoever picks the next toys sees many trends. Some are only loud, and some are over before a toy
reaches a shop. This page says which of 14 are worth a toy.

**Live demo: [trend-toy-shelf-check.demo.tanglement.ai](https://trend-toy-shelf-check.demo.tanglement.ai)**

The toy maker, trends, posts, searches, sales, costs and people are all made up.

![This morning's page with its cards](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trend-toy-shelf-check/docs/screenshot.png)

## Try it

1. Press **Check this morning's trends**. It reads "Two of 14 are worth a toy. Ten need more time. Two are only loud." Two cards appear, then "No third one today".
2. Choose **People are posting**. Six now pass and three cards show. The count line says the rule found 19 of 22 past sellers, but put 35 on the page that did not sell.
3. On the first card open **Test it with buyers**. It gives the stop rule and how often that rule names a false winner.
4. Press **Copy the page for nine o'clock**. The page is copied as plain text. Nothing is sent.

**Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Sentence and choice | How many pass, and how much proof is asked |
| Count line | Both mistakes of that rule on past trends |
| Cards, at most three | Evidence with dates, toy idea, money, shelf day, owner, next step |
| Loud trends | Struck out, with the reason |

## Why it is built this way

- **People are counted, not posts.** Near copies of one video count once. Accounts that only repost each other count as one. Declared paid and gifted posts are left out. An undeclared one is missed.
- **Growth is compared fairly.** It is set against the whole site's growth and the same weeks a year before. Search figures are used only as a ratio to one steady word in the same request.
- **A price cut is not demand.** Sales count only at normal price, with stock on the shelf, in stores that had the item before.
- **Both mistakes are shown.** The limits come from 80 past trends, and every count from the other 80, replayed week by week with only what had arrived. With first sales the rule finds 13 of 22 sellers and wrongly lists 3. For 9 of those 13 a 24 week toy reaches the shelf after the extra sales have halved. Posting and searching barely differs from posting alone: 18 found, 34 wrong.
- **The model only reads.** It sorts untagged posts and writes two sentences per card. Of 60 posts sorted by hand it put 57 under the right trend. Code rejects sentences with figures, unknown posts or safety claims. Code alone ranks the trends. Answers are recorded from a Claude model; with `LLM_GATEWAY_URL` set, a live one is tried first.

The past trends are invented. The counts show that the method works as written, not how well it would do in a real market.

![A loud trend struck out with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trend-toy-shelf-check/docs/detail.png)

## Who runs it this way

Each page was opened on 1 January 2027.

- [Exploding Topics](https://explodingtopics.com/methodology): a trend service that scores several kinds of source on growth, speed, seasonality and more, then has analysts review the top ones. This page adds the count of its own mistakes.
- [Google Trends help](https://support.google.com/trends/answer/4365533?hl=en): figures are shares scaled 0 to 100, and low volume shows as 0.
- [A published stopping rule](https://www.evanmiller.org/sequential-ab-testing.html): fix N first; a lead of twice the square root of N wins; at N in all, stop without a winner.
- [CPSC](https://www.cpsc.gov/Business--Manufacturing/Business-Education/Toy-Safety): toys for children of 12 and under need an outside laboratory test.
- [FTC](https://www.ftc.gov/business-guidance/resources/ftcs-endorsement-guides-what-people-are-asking): a free product or payment is a connection to be disclosed.
- [A large short-video site's research interface](https://developers.tiktok.com/products/research-api/): non-commercial research only. Real feeds need their own licence.

## Architecture

```mermaid
flowchart LR
  B[One page] --> A[FastAPI]
  A --> D[desk.py: cards and money]
  F[CSV and JSON exports] --> P[pipeline.py: people, searches, sales] --> D
  H[160 past trends] --> R[past.py: replay and similar curves] --> D
  P --> U[rules.py: three proof levels]
  R --> U
  D --> M[model.py: checks the sentences]
  M -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | CSV and JSON files, no database |
| AI | Recorded Claude answers; optional gateway |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/trend-toy-shelf-check
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m trendshelf
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no typed text, nothing stored.
- **Children:** posts from accounts marked under 18 are dropped first, and the buyers' test asks adults only.
- **Limits:** weekly data, not live. No toy here has been tested for safety or law.
- **Data:** the scripts in `tools/` write it.
- **Tests:** cover the planted traps, a figure from the future, and a post that tells the model to rank it first.
- **Assumption:** past trends arrive as weekly counts already cleaned.
- **Left out:** live feeds, chat, scores: the job is one page.
- **Main choice:** fixed rules decide and the model reads. Letting a model rank was not taken, because its mistakes cannot be counted the same way.
- **At ten times the size:** move files to a database and group posts in a nightly job.
- **Real data:** posts are personal data, so it would need a lawful basis, deletion on request, a chosen storage region and a licence for each feed.
