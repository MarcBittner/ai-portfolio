# saas-connector-sync-desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security-posture product is only as good as the copy of customer settings it holds, and that copy comes from SaaS APIs that rate-limit, fail halfway and change a field without warning. This desk pulls settings and permissions from three fictional SaaS providers into a store, with two clients side by side: a naive one (retry at once, no saved cursor, append rows) and a resilient one (obey Retry-After, back off with jitter, save a cursor after each page, upsert by id and version). Six failure scenarios break each. Then it shows what the stored copy says is risky, diagnoses what went wrong with an owner for each fix, and checks the result against reliability goals.

Synthetic data: three fictional providers (a file-sharing drive, a directory, an app-grant list); no real accounts, tokens or customers.

## Try this (about 3 minutes)

1. **Connectors.** Three providers with different page counts and different rate limits (two to four calls per ten seconds), and the six scenarios.
2. **Run a sync.** Pick *Rate-limit storm*, client *naive*, and run it. The timeline shows retries fired at once, three rejections, and the run giving up at 62% coverage. Switch the client to *resilient* and run again: one 429, a wait of the exact Retry-After, every page stored, no duplicates. Then try *Worker crash between apply and checkpoint*: the naive client starts over and writes 75 rows twice; the resilient one resumes at page 3, replays it, and the log says 25 duplicate rows were skipped. *Provider changes a field* stops both at 42% on purpose, because a retry cannot fix a payload that changed shape. **Write engineer note** asks for a three-sentence note from the facts and says which source wrote it.
3. **Posture findings.** What the stored copy says is risky (public links on confidential files, administrators without MFA, unverified apps with admin scope), most severe first. After a partial sync a banner says how many objects were seen: findings from half a store are a floor, not the picture.
4. **Troubleshoot.** Each cause is named with its evidence from the timeline, the fix, the owner (platform, partner engineering or product) and the test that would prove it fixed. **Verify fix** re-runs the same scenario with the resilient client and shows before and after, and what is still open (the schema change stays open and goes to the partner).
5. **Reliability goals.** Sync success of 99% and 95% of tenants fresh within 15 minutes, with an error budget. Runs you made here count; run the naive client a few times and the budget runs out.

## Why it is built this way

- **Retries are a policy, not a loop.** Retry only what can recover (429, 503, an expired token once); wait for the longer of Retry-After and exponential backoff with jitter; stop on a payload that is wrong, because another attempt only spends the rate limit.
- **Consistency comes from the write, not the fetch.** The cursor is saved after the page is applied, so a crash can only replay a page, never skip one; the upsert on (id, version) makes the replay harmless. A reconciliation against the source counts missing, stale and duplicate rows.
- **Virtual time.** A wait advances a clock instead of sleeping, so a minute of outage replays in milliseconds and every run is repeatable and testable.
- **Say how much was seen.** A posture finding is only as complete as the sync behind it, so coverage travels with the findings.
- **Code decides, a model writes.** Diagnoses, verdicts and numbers are plain tested rules. The model gets only the computed facts and its reply is dropped if it states a figure the facts do not contain.

What it does not do: call a real SaaS API, store customer data, or schedule syncs. The providers are deterministic simulations; the posture rules are a small starter set.

## Run locally

```bash
cd projects/saas-connector-sync-desk
./run.sh setup
./run.sh serve   # http://127.0.0.1:8079
./run.sh test
```

Set `LLM_GATEWAY_URL` to use model-written notes; without it everything runs on the rules-written notes.

## Technical details

- Python 3.11, FastAPI, pydantic, one static page, no database, no build step. Container: non-root, serves on `$PORT`, `GET /health`, 128 MB.
- `sim.py`: three providers with a sliding-window rate limit (429 with Retry-After), 503s, a token that is revoked mid-run and a renamed field; paginated cursors; a virtual `Clock`.
- `sync.py`: the engine and the two policies. Resilient: up to 6 attempts, delay = max(Retry-After, min(30 s, 2^n s) with jitter), one token refresh per run, schema check on each page, 120 s run deadline with the checkpoint kept, `(id, version)` upsert, cursor saved after apply. Naive: 3 immediate attempts, no refresh, no cursor, append. `reconcile` compares the store with the source.
- `posture.py`: nine rules over the stored objects with coverage caveat. `troubleshoot.py`: seven diagnoses from run evidence (rate, auth, schema, idempotency, checkpoint, availability, coverage), each with cause, fix, owner and acceptance test; the SLO and error-budget calculation. `brief.py`, `llm.py`: shared gateway client; figures of two or more digits must occur in the facts.
- API: `GET /health`, `GET /api/catalog`, `POST /api/sync`, `POST /api/note`, `POST /api/slo`.
- Tests: `tests/` (each scenario under both policies, wait at least Retry-After, no refetch of checkpointed pages, idempotent replay, naive duplicates, drift not retried, diagnoses and owners, partial-view caveat, error budget, note validator). CI: `projects-ci`.
