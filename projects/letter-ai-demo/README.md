# Revenue Floor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://letter-ai-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Salespeople prepare from scattered call notes and summaries that may claim
things the buyer did not say. This app scores deals by rules,
writes a meeting brief that labels the quotes it uses, and lets a seller practise a hard call first.

**Live demo: [letter-ai-demo.demo.tanglement.ai](https://letter-ai-demo.demo.tanglement.ai)**

All data is invented. The brief writer and practice buyer are rules, not a language model.

![An at-risk deal with its score, meeting brief and source quotes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/letter-ai-demo/docs/main.webp)

## Try it

In a desktop window, on a fresh visit:

1. On **Start**, press **Start with the at-risk deal**. Northgate Freight scores 27 of 100; the right-hand panel lists why.
2. Press **Prepare my brief**. Select a source label, such as "Sana, Dec 7", to highlight the quote.
3. Tick the box starting **Show the guardrail** and press **Write it again**. Two invented claims are left out and listed below with reasons.
4. Open **Practice calls**. In order, select each suggested line above the message box, press **Send** and wait. The buyer's mood climbs from 40 to 99. Press **End call and score** to see 100 / 100.
5. Open **Content library**, type "payback" in **Search assets** and select a result. Tick the box starting **Show the check** and press **Draft an email**. The invented sentence is marked.

## Screens

| Screen | What it does |
|---|---|
| Start | Starts a guided walk |
| Deals | Ten deals, weakest health first, with filters and search |
| Deal page | Score and its points, stage buttons, meeting brief and call quotes |
| Practice calls | Three rule-driven buyers, a mood meter and a scorecard |
| Content library | Searches 3,000 items by title, product and owner, and drafts an email for a deal |
| Under the hood | Request log, page speed, file sizes and test results |

## Why it is built this way

- **The score shows its arithmetic.** A deal starts at 62, and rules add or remove fixed points, each with a reason. Limit: the rules match words, so a buyer quote saying "We have not approved this" counts as a good sign. Moving a deal's stage does not change its score.
- **A brief claim citing a quote the deal lacks is left out.** The server checks the lines marked "Going well" or "Risk" and, when the brief finishes, lists what it removed. Limit: it checks that the quote exists, not that it supports the sentence. A false sentence citing a real quote passes, and questions and next steps are not checked.
- **An email claim must match its document's fact word for word.** A claim that does not is marked. Limit: **Copy** still includes it until you press **Remove 1**. Other sentences are not checked, nor is whether the document fits the deal.
- **A refused stage move is undone on the page.** On Meridian Foods, in legal review, a move shows at once. The server refuses it, and the old stage returns with the reason. Limit: the page shows the wrong stage until the answer arrives.
- **Practice scoring follows a visible scorecard.** It lists six targets, and "You must sign today" takes the mood from 40 to 25. Limit: it reads keywords. "Sign now or lose this price" is not read as pressure, and five nonsense lines with the right words scored 100.

![The guardrail message naming two removed claims](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/letter-ai-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] <-->|JSON, text streams| A[FastAPI]
  D[Invented data in code] --> A
  A --> W[Scores and brief: rules]
  W --> V[Source check]
  A --> P[Practice buyer: rules]
  A --> L[Library search and draft check]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Redux Toolkit, Material UI 6, Vite |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | Python data in `data.py`; stage changes and practice calls held in memory, no database |
| Tests | pytest, Vitest, Testing Library, axe |

## Run it

Needs Python 3.11 or newer and Node; tested on Python 3.13 and Node 22.

```bash
cd projects/letter-ai-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
cd web && npm ci && npm test && npm run build && cd ..
uvicorn revfloor.api:app --port 8765
```

Then open http://localhost:8765.

## Technical details

- **Privacy:** A two-hour cookie links a visitor to stage changes and practice calls held in memory, for up to 400 visitors.
- **Caching:** deal and library reads carry an ETag, and a request sending back that exact tag for an unchanged answer gets an empty 304. The buyer list has none.
- **Library list:** only rows near the view are drawn.
- **Stages:** the server refuses a forward jump of more than one stage, and moves on the deal in legal review. Backward moves may skip stages.
- **Passing a practice call:** 75 points, no pressure line and a final mood of at least 50.
- **Tests:** 24 API and 46 page tests passed.
- **Not included:** a language model, call recordings, sign-in or storage of stage changes or calls that survives a restart.
