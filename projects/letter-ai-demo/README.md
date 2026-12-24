# Revenue Floor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://letter-ai-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Salespeople walk into meetings with notes scattered over calls, and summaries that may claim
things the buyer did not say. This app scores each deal from call quotes, writes a meeting
brief with a source beside its claims, and lets a seller practise a hard call first.

**Live demo: [letter-ai-demo.demo.tanglement.ai](https://letter-ai-demo.demo.tanglement.ai)**

All deals, people, quotes and documents are invented. The writer and the practice buyer are rules, not a language model.

![An at-risk deal with its score, meeting brief and source quotes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/letter-ai-demo/docs/main.webp)

## Try it

1. On **Start**, press **Start with the at-risk deal**. Northgate Freight scores 27 of 100, and the right column shows the points that add up to it.
2. Press **Prepare my brief**. The text streams in. Select a source label, such as "Sana, Dec 7", to jump to the exact quote.
3. Tick the box starting **Show the guardrail** and press **Write it again**. Two invented claims are removed before they are shown, each with a reason.
4. Open **Practice calls** and send the suggested lines in order. The buyer's mood climbs from 40 to 99. Press **End call and score** to see 100 out of 100.
5. Open **Content library**, search "payback" and open a document. Tick the box starting **Show the check** and press **Draft an email**. The invented sentence is marked.

## Screens

| Screen | What it does |
|---|---|
| Start | Explains the app and opens the guided walk |
| Deals | Ranks ten deals by health; each opens with its score, brief and call quotes |
| Practice calls | Three buyers who answer by rules, with a mood meter and a scorecard |
| Content library | Searches 3,000 documents and drafts an email from one of them |
| Under the hood | Live request counts, page speed, file sizes and test results |

## Why it is built this way

- **The score shows its arithmetic.** A deal starts at 62, and each rule adds or removes fixed points with its reason. Limit: the rules match words, so "We have not approved this" still counts as a good sign. The weights are a judgement, not a forecast.
- **A claim citing a quote that does not exist is removed.** Code checks the brief on the server before it is sent. Limit: it checks that the quote exists, not that it supports the sentence. A false sentence with a real quote attached got through, and the questions and next steps are not checked.
- **An email claim must repeat a fact from its document word for word.** Anything else is marked for removal. Limit: this fits a writer that quotes. Only sentences labelled as claims are checked.
- **A refused change is undone on the page.** On Meridian Foods, in legal review, a stage move shows at once. The server refuses it, and the old stage returns with the reason. Limit: the page shows the wrong stage until the answer arrives.
- **Practice scoring follows visible rules.** The scorecard lists six targets, and a pressure line such as "You must sign today" lowers the mood by 15. Limit: it reads keywords. Five nonsense lines with the right words also scored 100.

![The guardrail message naming two removed claims](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/letter-ai-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page with Redux store] -->|JSON, ETag| A[FastAPI]
  A -->|text stream| B
  A --> S[Deal signals and score]
  S --> W[Brief writer: rules]
  W --> V[Source check]
  V --> A
  A --> P[Practice buyer: rules]
  A --> L[Library search and draft check]
  D[Invented data in code] --> S
  D --> L
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Redux Toolkit, Material UI 6, Vite |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | Python data in `data.py`; visitor changes in memory, no database |
| Tests | pytest for the API; Vitest, Testing Library and axe for the page |

## Run it

Needs Python 3.11 or newer, and Node 20 or newer.

```bash
cd projects/letter-ai-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
cd web && npm ci && npm test && npm run build && cd ..
uvicorn revfloor.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. A cookie that lasts two hours links a visitor to stage changes and practice calls held in memory. The server keeps up to 400 visitors and drops the least recently used first.
- **Caching:** the page keeps the last answer per address and asks whether it changed. An unchanged deals list comes back as an empty 304 reply.
- **Streaming:** briefs, drafts and practice replies use `fetch` with a small parser, so a stop button can cancel them.
- **Library list:** it draws only the rows in view. A search with 144 results drew 15 rows.
- **Stage rules:** a deal moves forward one stage at a time.
- **Settings:** `API_LATENCY_MS` slows reads and `STREAM_DELAY_MS` sets the pace of streamed words.
- **Tests:** `tests/` covers scores, the source check, drafts and practice calls.
- **Not included:** a language model, call recordings, sign-in, and storage that survives a restart.
