# live-room-engagement-backend

The backend behind a live audio room is a small set of hard promises: a reaction tap is never counted twice, one noisy user cannot flood a room, a million listeners do not each receive a million messages, a great moment can be clipped after the fact, and when a launch is an experiment the numbers can be trusted. This demo builds each of those promises on Python, FastAPI and Postgres, and shows them working on synthetic data.

**Live:** https://live-room-engagement-backend.demo.tanglement.ai (no real users or audio).

## Try this (about 3 minutes)

1. **Reactions.** Press a reaction button, then **Retry the same reaction 3 times**. The first call is `accepted`, the others `duplicate`: one row in Postgres, and retries do not use up your rate limit.
2. Press **Send 25 reactions in a burst**. The bucket holds 10 and refills at 5 a second, so roughly the first 10 to 14 are accepted (the browser sends them over a second or so) and the rest get HTTP 429 with a `Retry-After`. The ticker shows what a second listener on the room WebSocket receives: counts per 250 ms window, not one message per tap.
3. **Replay and clips.** A 30-minute replay holds about 2,900 reactions. Postgres bins them; three peaks (a joke, applause, a closing moment) become suggested clip windows. Save the top one as a clip marker and watch it turn green.
4. **Fan-out at scale.** Slide listeners to 1,000,000 at 80 reactions a second. Naive fan-out is billions of messages a minute; coalescing keeps every listener at four a second at most.
5. **Experiment readout.** "Nudge works" shows a clear lift on first-day room joins and week-two return. "No real effect" shows what noise looks like. "Broken logging" drops exposures for one arm, and the readout refuses to give a verdict because the sample split is wrong. **Run the experiment-tooling check** simulates 200 experiments and gates the false-positive rate, the power and the split check.

## Why it is built this way

- **Idempotency is a database constraint.** `UNIQUE (room_id, user_id, event_id)` plus `INSERT ... ON CONFLICT DO NOTHING RETURNING`. Duplicates are looked up before the rate limiter runs, so a network retry never costs a token.
- **Rate limits are per user per room.** A token bucket (burst 10, 5 a second). It lives in process here; the same state moves to Redis when the API runs on several nodes.
- **Fan-out is coalesced and sharded.** Reactions inside a window are counted and sent as one tick per listener; shard relays of 500 listeners keep the API's own outbound count small. The scale tab is a model with a seeded arrival process, not a load test, and says so.
- **Clips come from the data.** Reactions are stored with their offset in the room, so replays, highlights and clip suggestions are queries over one table.
- **The experiment readout checks itself first.** Users are assigned by a stable hash. The sample-ratio check runs before any effect is read, then two-proportion tests with intervals and the users per arm needed to confirm the effect. The significance code comes from `prototype-ab-significance-lab` (Wilson intervals, seeded bootstrap, sample size); the paired test there is replaced by an unpaired one because the two arms are different people.

## Run it

```
pip install -e '.[dev]'
pytest -q                                  # in-memory store
TEST_DATABASE_URL=postgresql://localhost/lreb_test pytest -q   # same tests against Postgres too
PYTHONPATH=src uvicorn lreb.api:app --port 8080                # in-memory store
DATABASE_URL=postgresql://localhost/lreb PYTHONPATH=src uvicorn lreb.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, psycopg 3, one static page. The container runs its own Postgres (data on a volume), listens on `$PORT`, `GET /health` reports the store in use, 448 MB.
- `store.py`: one interface, two backends (`PgStore`, `MemStore`); every API test runs against both when `TEST_DATABASE_URL` is set. Replay bins are a SQL `GROUP BY offset_ms / 10000`; the experiment counts are `count(*) FILTER (WHERE ...)` grouped by arm.
- `ratelimit.py`: token bucket with an injectable clock, so tests are exact. `fanout.py`: window coalescing and the WebSocket hub (a 250 ms flush task per process). `clips.py`: peak bins at three times the mean, padded one bin, overlaps dropped.
- `experiment.py`: SHA-256 bucket assignment, 20,000 seeded users per scenario, outcomes `joined_d1` and `returned_w2`; `evaluate()` runs 200 simulated experiments at 4,000 per arm: false positives at most 10%, power for a +4 point lift at least 90%, a 12% exposure loss flagged and clean splits not.
- Data model fits DynamoDB as well: reactions keyed by `(room, offset bucket)` with the event id as a conditional-put guard. Not built here.
- Limits: synthetic reactions and users; no audio; no authentication; the fan-out numbers are a model; the rate limiter is single-node.
