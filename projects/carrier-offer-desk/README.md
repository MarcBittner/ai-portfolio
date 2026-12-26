# Carrier offer desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://carrier-offer-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A freight broker has a load that picks up this afternoon and no truck. Offer too little and the
pickup is missed. Offer too much and the margin goes. This desk reads each reply, says what to offer
next, and says when not to trust its number.

**Live demo: [carrier-offer-desk-demo.tanglement.dev](https://carrier-offer-desk-demo.tanglement.dev)**

The load, the carriers and the offer log are invented.

![The next offer, with the carrier replies it rests on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carrier-offer-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**, then **Send offer**. The carrier wants $2,750. The chance of an ordinary day falls to 35%, and the button now says **Approve and send offer**. If a reply says "Needs you", settle it first.
2. Press **Approve and send offer** twice. The offer climbs to $2,575, then $2,650. The second carrier says yes at once, but its authority is 11 days old, so it cannot be booked.
3. Press **Approve and send offer** once more, then **Book at** $2,650. It shows what the usual habit would have paid.
4. Open **What each part is worth**. Of the three parts, only one has proved its place. Set **Broken days in 100** to 30 and press **Replay the loads**. The ordinary-day check now reads "Keep it".
5. Set **Broken days in 100** back to 8, set **Room in a carrier's ask, %** to 50, and press **Replay the loads**. That breaks an assumption of the desk, and the whole desk now reads "Drop it".

## Screens

| Screen | What it does |
|---|---|
| Cover this load | The next offer and why, the ordinary-day check, the carrier replies, and your own replies, load and offer log |
| What each part is worth | Covers invented loads with and without each part, and gives each part a verdict in dollars |

## How the AI is kept honest

- **The model reads, it does not price.** It turns a message into one of five readings, and arithmetic turns those into an offer. The limit: a wrong reading moves the offer until a person corrects it.
- **A reading needs the carrier's own words.** Code checks that the quoted words and the amount are in the message, and drops the reading if not. The reply waits for a person where the model and the fixed rules differ, or where a price comes with another day. The limit: a true quote can still be misunderstood when the rules find nothing.
- **A no is sorted by its reason.** "Loaded till Thursday" says nothing about the rate, so it only lowers the share of carriers with a truck. The limit: on the sample lane the replay finds no proof that this pays for itself.
- **The desk doubts its own history.** It keeps two views of today, ordinary and broken, and each reply shifts the weight. Below 50% for ordinary, the page asks for approval. The limit: this check costs a few dollars a load on calm days.
- **Each part has to earn its place.** The replay takes one part out and covers the same loads again. The limit: the invented carriers follow the kind of curve the desk assumes, so its results flatter the desk.

![The replay with a verdict for each part](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/carrier-offer-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the load] -->|load, log, replies| A[FastAPI]
  A --> R[reader.py: reply to reading]
  R -. optional .-> M[Language model]
  R --> L[learn.py: today's rate]
  L --> P[plan.py: run of offers]
  P --> D[desk.py: carrier check and approval]
  A --> W[replay.py: worth of each part]
  W --> L
  W --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Rate and offers | NumPy |
| Page | TypeScript, React 18, Vite |
| Model | A chat completions address, called with httpx |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/carrier-offer-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
python -m uvicorn offerdesk.main:app --port 8080
```

Then open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` first, and `LLM_MODEL` and `LLM_API_KEY` if the address needs them.

## Technical details

- **The rate:** a yes puts a carrier's lowest rate at or under the offer, a refusal above it. A named rate is taken to be at most 10% above it. The lane's curve is fitted to offers taken and refused.
- **The offers:** planned as one run, and worked out again after each reply. The tests compare the run with a search of all schedules on 40 small cases.
- **Privacy:** the load and replies stay in the browser and are sent with each request. The server writes none to disk. Recent offer logs stay in its memory. A model, when set, receives the carrier's message, the offer and a scrambled visitor address.
- **Without a model:** fixed rules read the reply, and the page says so.
- **Limits:** one offer at a time. An ask is treated as gone after the next reply. The size of an ordinary day, 4%, and of a broken one, 20%, are set by hand.
- **Not included:** sign-in, real messages, load boards, carrier databases.
