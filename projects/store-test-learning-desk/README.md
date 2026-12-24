# Which A/B test should this store run next?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://store-test-learning-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A platform that advises online stores learns from the A/B tests those stores ran. If it learns from winners only,
it promises uplifts that do not come. This desk leaves out the misleading tests, estimates what a change will do at
one store, and checks on past tests whether the learner is good enough to release.

**Live demo: [store-test-learning-desk-demo.tanglement.dev](https://store-test-learning-desk-demo.tanglement.dev)**

All stores, tests and results are invented.

![Two answers for one store: averaging past winners against this desk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-test-learning-desk/docs/screenshot.png)

## Try it

1. Open the page. For **Home 1**, averaging past winners says a countdown timer brings +33.3%. The desk says test the delivery date, and expect +4.3%. Press **See what is wrong with it**: the winners are case studies, and the other tests of the timer mostly lost.
2. Press **See the evidence**, then **Record result** with **No difference** filled in. The estimate for this store falls to +2.3%. Other stores move as well, by less.
3. Press **Undo this result**, pick **Broken split**, and press **Record result**. The desk says the test taught nothing, and no estimate moves.
4. Press **Write the note**, **Add a bad sentence**, then **Check the wording**. The check names the number, the store and the promise that must go.
5. Press **Go to the release check**. All four checks are met. Switch off **Keep private stores private** and the answer turns to **Do not release**.

## Screens

| Screen | What it does |
|---|---|
| Next test | Ranks the changes for one store, shows the evidence, records a result and writes the note |
| Test ledger | Lists each test with the reason it was left out, and reads your own CSV |
| Release check | Replays the ledger in date order and decides whether the learner may replace the old method |

## How the AI is kept honest

- **Bad evidence is left out before the estimate, with its reason.** Four rules look for broken traffic splits, case studies, tests under 30 orders and private stores. They see counts and labels only, so a test that was set up wrongly but split evenly gets through.
- **The estimate shows its working.** It is a weighted sum of the usable tests, pulled towards 0%. The table shows how far each one pulls, and the pulls add up to the estimate.
- **The learner has to beat simple methods on tests it has not seen.** One rival is "always say 0%", which is harder to beat than the average of winners. If the gap could be luck, the desk says to run it silently first.
- **A model may write the note, but code decides if it can be sent.** Code checks the numbers, the cited tests, other stores' names and words that promise. It reads digits, so a number written out in words is not caught.
- **It works without a model.** If none is connected, or its note is refused, a rule writes the note and the page says so.

![A rule switched off, and the release check that fails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/store-test-learning-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, ledger kept in the browser] -->|ledger with each request| A[FastAPI]
  A --> L[Ledger checks]
  L --> E[Estimates in NumPy]
  E --> R[Ranking and result]
  E --> G[Replay and release check]
  R --> N[Note checks]
  N <-->|optional| M[Chat model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Pydantic |
| Estimates | NumPy |
| Model | A chat completions endpoint through httpx, optional |
| Tests | pytest and Vitest |

## Run it

Needs Docker, or Python 3.11 and Node 22.

```bash
docker build -t store-test-learning-desk .
docker run -p 8080:8080 store-test-learning-desk
```

Tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Model of the effect:** the log of the conversion ratio is split into a part for the change, a part for the trade and a part for the store. The sizes of the three parts are averaged over a grid, weighted by how well they explain the usable tests.
- **Worth:** the extra margin over 180 days from a 4-week test, if the change stays only when it looks better. Building costs $700 a day.
- **Privacy:** the ledger lives in the visitor's browser and is sent with each request. If a model is connected, **Write the note** sends it the figures of that one change. The server keeps no copy. A private store's tests do not move another store's estimate, and a test covers this.
- **Settings:** `LLM_GATEWAY_URL` connects a model. `LLM_MODEL` and `LLM_API_KEY` are optional.
- **Data:** `tools/make_sample.py` draws true effects and then random orders. The seed was picked because its sample passes the release check. Of seeds 1 to 40, 23 pass and 17 are told to run silently first.
- **Limits:** 200 tests in a ledger, the last 60 replayed. Conversion only, not order value or returns. Traffic is taken as planned 50/50. Tests stopped early are kept with a warning, because leaving them out would hide good results.
- **Not included:** sign-in, a link to a testing tool, and the building of the change itself.
