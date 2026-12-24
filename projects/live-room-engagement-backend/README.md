# Live audio room backend

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://live-room-engagement-backend.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Listeners in a live audio room tap reactions, and each tap has to be counted fairly without
flooding anyone. This demo shows that part, plus clip suggestions and a test of a new feature.

**Live demo: [live-room-engagement-backend.demo.tanglement.ai](https://live-room-engagement-backend.demo.tanglement.ai)**

The users, reactions and results are invented. There is no audio.

![Reaction buttons with a burst partly rate limited](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-room-engagement-backend/docs/main.webp)

## Try it

1. On **Reactions**, press **Retry the same reaction 3 times**. The page reads "accepted, duplicate, duplicate".
2. Press **Send 25 reactions in a burst**. The page counts accepted and rate limited taps. On a fast connection that is about ten and fifteen.
3. Open **Replay and clips** and press **Save the top suggestion as a clip marker**. On fresh data three suggested windows are listed, and the saved one turns green.
4. Open **Fan-out at scale** and drag listeners to 1,000,000. One minute at 80 reactions a second is shown as billions of messages sent one by one, or 240,000,000 when grouped.
5. Open **Experiment readout**, press **Broken logging**, then **Run the experiment-tooling check**. The readout says not to trust the result.

## What it does

| Part | What it does |
|---|---|
| Reactions | Sends taps to a live room and shows the counts a second listener receives |
| Replay and clips | Charts a 30 minute replay and suggests clips around busy moments |
| Fan-out at scale | Models messages per minute for a chosen audience |
| Experiment readout | Compares two groups of invented users and gives a verdict |

## Why it is built this way

- **A retried tap is stored once.** The database has a unique key on room, user and event id, and a stored repeat is found before the rate limit is applied. Two copies sent at the same moment may both count against the limit.
- **Each user has a rate limit in each room.** A bucket holds 10 taps and refills at 5 a second. It lives in one process, and the user id is taken on trust, so a new id gets a fresh bucket.
- **Live listeners get grouped counts.** Taps in a 250 ms window are added up and sent as one message. The shard relays on the scale tab are a model and are not built.
- **The experiment checks its split first.** If the two groups differ in size more than chance allows, the verdict says not to read the result. The figures are still shown.

![An experiment readout refusing a broken sample split](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/live-room-engagement-backend/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|HTTP| A[FastAPI]
  A -->|WebSocket counts| B
  A --> L[Rate limiter in memory]
  A --> D[(Postgres or in-memory store)]
  A --> C[Clips, fan-out model, statistics]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Store | PostgreSQL through psycopg, or memory when `DATABASE_URL` is unset |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. With `DATABASE_URL` unset this runs on the in-memory store.

```bash
cd projects/live-room-engagement-backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn lreb.api:app --port 8080
```

For Postgres, set `DATABASE_URL` before starting. Set `TEST_DATABASE_URL` to run the API tests against it too; those tests empty the tables.

## Technical details

- **Clips:** reactions are counted in 10 second bins. A bin with at least three times the average, and at least five, is a peak. Up to five windows are kept.
- **Saved clips:** 1 to 120 seconds, with no login and no rate limit.
- **Experiment:** 20,000 users are assigned by a hash of their id, with outcomes generated in code. The split check flags p below 0.001.
- **Tooling check:** 200 simulated experiments each for false positives and detection, 4,000 per group. It passes with false positives at 10% or less, detection of a four point lift at 90% or more, the broken split caught and healthy splits flagged at 1% or less.
- **Privacy:** the store keeps the room, user id, event id, kind and time offset of each accepted tap. The demo page sends the id `u-demo`.
- **Long running rooms:** on Postgres the live room's clock starts when the database is first set up. After about 25 days, a tap from the page no longer fits the time column and fails.
- **Not included:** audio, login, and a rate limit shared between servers. The fan-out figures are a model, not a load test.
