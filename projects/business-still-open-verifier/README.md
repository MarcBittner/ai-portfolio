# Is this business still open?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://business-still-open-verifier.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An assistant that says a restaurant is open when it closed months ago wastes someone's trip.
This app weighs dated clues about one business, such as its website, a map listing, news and
reviews, and answers open or closed with the evidence behind it, says unknown, or asks for
a phone call.

**Live demo: [business-still-open-verifier.demo.tanglement.ai](https://business-still-open-verifier.demo.tanglement.ai)**

All businesses and evidence are invented, and publishing is simulated.

![A status with the evidence that decided it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/business-still-open-verifier/docs/main.webp)

## Try it

1. Open the page. **The website is still up, the business closed** is selected. Press **Run it**: the old website is too old to count, and the status is closed, citing e2 and e3.
2. Press **Publish to the API (simulated)**. The **Audit** box records it.
3. Press **Everything is more than six months old**, then **Run it**. The answer is unknown.
4. Press **Two equally strong sources disagree**, then **Run it**. No answer is proposed; it asks for a phone call.
5. Under **Bad proposals**, press **Call a place open on 8-month-old evidence**. It is rejected.

## What it does

| Part | What it does |
|---|---|
| Cases | Five invented businesses with dated evidence |
| Checks | Status, cited evidence and date compared with the computed ones |
| API response | The status, with date and evidence where there are some, plus what to do next |
| Model button | **Ask the model first** asks a small model, except on the tie case |
| Bad proposals | Five wrong answers written by hand |
| Audit and eval | Decisions taken, and the offline test results |

## How the AI is kept honest

- **The status is computed by code.** Official sources weigh 3, listings and news 2, reviews 1. A model answer is accepted only if its status, cited ids and date equal the computed ones.
- **Old evidence fades.** It counts in full for 30 days, half up to 90, a quarter up to 180, and nothing after that.
- **Stale means unknown.** When no piece of evidence is within 180 days, the computed status is unknown.
- **The tie case is not guessed.** The built-in tie case returns before any model is asked.

![A stale open answer rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/business-still-open-verifier/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Run logic]
  E --> R[Weights and checks]
  E --> G[Model gateway]
  A --> L[(Runs and audit in memory)]
  A --> V[Offline eval] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Scoring | Python |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/business-still-open-verifier
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Fixed date:** today is set to 2026-12-08, so the demo gives the same ages each time.
- **Ties:** the hand-marked tie case gets the phone call message. Another equal score would be computed as a status named tie.
- **Model calls:** for cases with an answer, without a gateway, when its offline tier answers or when a text reply holds no JSON, the page shows the computed answer. A reply of an unexpected shape can cause a server error.
- **Storage:** runs and decisions are held in memory and lost on restart. Past 200 runs, new ones share an id and overwrite each other.
- **Privacy:** in model mode, except for the tie case, the case text goes to the gateway, with a visitor id taken from the `X-Forwarded-For` header or the connection.
- **Eval:** ten rows: five cases and five wrong proposals. It tests these rules on these cases, not accuracy on real businesses.
- **Not included:** live crawling, real map data or a public API.
