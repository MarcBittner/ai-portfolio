# Ad request latency SLO board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-request-latency-slo-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A video player waits only a short time for an ad. This board shows when ad requests take more than 100 ms, where the time went, and whether a proposed platform change would fix it. A model can give a second opinion.

**Live demo: [https://ad-request-latency-slo-board.demo.tanglement.ai](https://ad-request-latency-slo-board.demo.tanglement.ai)**

Traffic, campaigns and bids are invented.

![A slow ad request traced to its cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-request-latency-slo-board/docs/main.webp)

## Try it

1. The page opens on **A cache pod restarted during a node upgrade**. It says to page, and the slow request missed the audience cache.
2. Press **Add a PodDisruptionBudget and warm a cache replica before it takes traffic**. The trial passes. Type in **Approver name** and press **Approve and apply**.
3. Press **One demand partner got slow**, then **Cap the bidder wait at 60 ms and run the auction on the bids in hand**. It passes, keeping 98.0% of revenue.
4. Press **Slow with no slow span**, then **Remove the CPU limit (keep the request) and set GOMAXPROCS from the request**. It passes.
5. Press **A three-minute spike**: no page. Then press **Run the eval**.

## What it does

| Part of the page | What it does |
| --- | --- |
| 1. Pick an incident | Five simulated situations |
| 2. Is it worth waking someone? | Latency figures, burn rates and the page decision |
| 3. Where the slow request spent its time | Spans, the cause, supporting lines and the model's opinion |
| 4. Try a fix before it ships | Before and after times, the change text and approval |
| 5. Does it hold up? | The eval table and the alert rules |

## How the AI is kept honest

- **The model only gives a second opinion.** It reads a summary of span times and is asked for one of four causes. An unknown cause is ignored, and a disagreement is reported without acting on it. The limit: agreement proves nothing.
- **A fix is tried before approval.** It passes if the request drops to 100 ms or less and its check holds, and the server will not apply a failed one. The bidder cap's check is revenue over 200 replayed auctions, so one request can get a different winner. The limit: the CPU result is simulated with no answer compared, and the cache check calls the same function twice.
- **A page needs two windows.** The one-hour and five-minute burn rates must both exceed 14.4. The limit: they come from a sample and an assumed fault length, not from history.
- **Time no span covers counts.** CPU throttling shows as a gap between spans. The limit: the simulator inserts that gap itself.

![A throttled request with time no span covers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-request-latency-slo-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> S[Simulated ad service]
  S --> C[Cause and burn rate]
  C --> T[Trial of a fix]
  C -.second opinion.-> G[Model gateway]
  T --> P
```

## Stack

| Layer | Choice |
| --- | --- |
| Language | Python 3.11 or newer |
| Server | FastAPI and Uvicorn |
| Page | One static HTML file |
| Database | None |
| Model | Optional, through an HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/ad-request-latency-slo-board
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m adslo.evaluate
uvicorn adslo.api:app --port 8080
```

## Technical details

**Privacy.** When you ask the model, the gateway receives a fixed instruction, the span summary and a visitor id taken from a proxy header if there is one. The approver name is returned to the page and not stored.

**Data.** The cache replay, campaign rules and auctions are run by the code. Milliseconds are modelled, with seeded random variation, so results repeat. This is not a benchmark. Request rate and pod count are labels. Cluster events, config differences and throttling metrics are simulated text.

**Limits.**
- There is no login.
- Approval only returns a message. Nothing is rolled out.
- The count of unfilled ad slots is shown but is not a pass condition.
- Some malformed gateway replies cause a server error.

**Tests.** `pytest -q` covers causes, paging, fixes, approval and the model reply check with a stand-in model. `python -m adslo.evaluate` replays five injected faults ten times each. It shows that the rules tell these apart, not how they do on others.

**Not included.** A real cluster, real traffic and a database.
