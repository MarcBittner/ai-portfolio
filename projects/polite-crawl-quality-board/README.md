# A web crawler that paces itself and holds back bad data

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://polite-crawl-quality-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A crawler can push too hard and get blocked, or keep running while a site changes and half-empty
records reach customers. This app crawls eight simulated company
directories and shows how pacing, retries and a release check deal with them.

**Live demo: [polite-crawl-quality-board.demo.tanglement.ai](https://polite-crawl-quality-board.demo.tanglement.ai)**

All sites and companies are invented.

![Release check and host table after a paced crawl](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/polite-crawl-quality-board/docs/main.webp)

## Try it

1. Press **1. Run the polite crawl**. In a few seconds the release gate marks five sources publish and three hold: a hostname that does not resolve, an expired login, and a redesigned page with two fields missing.
2. Under the failures heading, press **Diagnose** on a failed host. It names a cause, a next step and who decided.
3. Press **2. Run it without pacing**. A table headed "Side by side" compares the runs: the unpaced one gets banned by one site and collects fewer pages.
4. Press **3. Run the checks**. Six checks run both crawlers again.
5. Set **writer queue limit** to 2 and press **1. Run the polite crawl** again. The peak writer queue reads 2 or less.

## What it does

| Part | What it does |
|---|---|
| Run the polite crawl, Run it without pacing | Crawl the eight sites with or without pacing |
| fetch workers, writer queue limit | Settings for the paced crawl |
| pages collected | A tile beside page attempts (labelled requests sent), peak writer queue and bans |
| Release gate | Publish or hold for each source, with the share of pages and fields filled |
| Hosts | Response codes per site and whether it is open, closed or banned |
| Failures | The connection trace of each failed site, with a **Diagnose** button |
| Checks | The result of each check and its evidence |

## How the AI is kept honest

A model is asked only why a fetch failed.

- **The quoted line must show the cause.** The model picks one of five causes and copies a trace line. Code accepts it only if the trace holds the quoted text and that line carries the marker for the cause. The limit: a very short quote can match, because code then keeps the whole line.
- **The rules answer otherwise.** With no gateway, a gateway HTTP error or a rejected answer, fixed markers decide. A trace with no marker is left for a person. The limit: some oddly shaped replies, such as a list as the cause, fail the request instead.

Crawling and release decisions use no model:

- **One request in flight per host.** A lock per site spaces page attempts, and a 429 widens the gap. The limit: the rendering call follows at once, the unpaced run drops the lock, and the wait after a 429 is a fixed 2 simulated seconds rather than read from the reply.
- **A bounded queue to the writer.** In the paced run fetchers wait when the writer is slow. The limit: the list of pages still to fetch and the collected records sit in memory with no bound.
- **200 OK is not success.** A source is held below 90% of its pages or below 95% filled in any field. The limit: a filled but wrong value passes. The hold is a label here and no release is served.

![The paced and unpaced runs side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/polite-crawl-quality-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app] --> F[Fetcher tasks]
  F <--> S[Simulated sites]
  F --> Q[Writer queue] --> W[Writer] --> G[Release check] --> A
  A -->|Diagnose| D[Rules]
  D -->|optional| M[Model gateway] --> V[Check the quote] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, asyncio, FastAPI, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Simulated sites, held in memory |
| AI | An optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/polite-crawl-quality-board
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m crawl.evaluate
uvicorn crawl.api:app --port 8080
```

Open http://localhost:8080. To let a model diagnose failures, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions` before starting. The app sends it no key and no model name.

## Technical details

- **Privacy:** With a gateway set, Diagnose sends it the trace and a random page id. The route also accepts lines you write yourself, up to 12 lines of 200 characters, and forwards them.
- **Retries:** a 429 or 503 is tried up to four times, with a random backoff in the paced run. In the paced run a login redirect or a block opens that site's stop switch at once, and three name failures do the same.
- **Release check:** agreement with earlier records is measured but does not change the decision.
- **Limits:** no real site is contacted. Up to three crawls or check runs go at once.
- **Tests:** bans, the queue, retries, the login stop, the redesign hold and rejected model answers.
- **Not included:** no browser, proxies, packet capture, durable work list or accounts.
