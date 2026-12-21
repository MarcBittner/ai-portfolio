# interview-practice-api

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![Question bank, measured bottleneck check, practice session and security checks](docs/screenshot.png)

A small backend for a technical-interview preparation product: REST APIs for interview content, practice sessions and learning progress over a relational question bank; measured improvements to database queries, caching and background processing; and owner-only access, strict input validation and redacted user data.

**Live demo:** https://interview-practice-api-demo.tanglement.ai · synthetic question bank and synthetic users.

## Try it in three minutes

1. **Question bank API.** Press *Search questions*. The response shows `cache: miss`, the server-side query time and the rows; answer keys are not in the response. Press it again and the response shows `cache: hit` with no database query. Change the topic or search term and the cache is bypassed for the new filter.
2. **Measured bottlenecks.** Press *Run measurement*. The API times, on this request: the same filter-and-sort query against an unindexed copy of the bank and against the table with the composite index (both plans are shown; the row ids match); an uncached database read against a cache lookup; and an inline progress rollup over the learner's attempts against enqueueing the job. Numbers are measured live, not fixed in the page.
3. **Practice session and progress.** Pick Maya, topic databases, press *Start practice session*. Each card shows choices without the answer key. Click an answer: the response records the attempt, reveals the correct choice and queues a progress rollup job. The job panel polls until the background worker finishes, then the progress table shows per-topic attempts, correct answers and recency-weighted mastery.
4. **Access controls, validation and user data.** Press the buttons under section 3. Reading Maya's session with Devon's token is refused with 404; a learner or reviewer cannot add question content (403); the admin's valid question returns 201 and clears cached searches, while a malformed one returns 422 with the field reason; an out-of-range answer is 422; the audit log is admin/reviewer only, and the admin view shows emails masked (`m***@example.com`) with no tokens or answer text.

## Why it is built this way

- **Owner-only by construction.** Every session and progress query filters by the authenticated learner id. Another learner's id answers the same as an unknown id (404), so session ids cannot be enumerated. Content writes require the admin role; aggregate review access requires reviewer or admin and returns no learner identifiers. Tokens are stored as SHA-256 hashes and never written to logs.
- **Validation at the boundary.** Request bodies are typed and constrained (topic in a known list, choice count and distinctness, `answer_index` in range, control characters rejected, length caps). Choices are checked against the stored question before scoring. All SQL uses bound parameters.
- **Safe user data.** The API never returns raw emails; audit details are redacted with masked emails and redacted tokens. Answer keys are withheld from content and unanswered-session responses and revealed only after an answer is recorded.
- **Measured, not asserted.** The bottleneck panel runs the legacy and indexed queries against two real tables and compares their `EXPLAIN QUERY PLAN` output and timings. The cache is a real TTL cache with hit/miss counters, invalidated on content writes. The progress rollup is a real background job in a durable `jobs` table with atomic claim, deduplication, attempts, backoff and a failure state.
- **Small on purpose.** Python 3.11, FastAPI and SQLite in one process; the whole demo fits in 128 MB and rebuilds its synthetic state on start.

## Run it locally

```bash
cd projects/interview-practice-api
pip install -e ".[dev]"
PYTHONPATH=src uvicorn practice_api.api:app --port 8080
pytest -q
ruff check src tests
```

Open http://127.0.0.1:8080 for the guided page (the deployed page is at the Live link above).

## Technical details

- **Stack:** Python 3.11, FastAPI, Pydantic v2, SQLite (`sqlite3`), one static page, `pytest`, `ruff`. Container: non-root user, `$PORT`, `GET /health`, 128 MB guidance in `oracle.conf`.
- **Data model:** `learners` (role, SHA-256 token hash), `questions` (indexed `(topic, difficulty, created_at DESC, id DESC)`) plus a `questions_unindexed` copy for the before/after measurement, `sessions`, `session_items`, `attempts`, `progress_rollups` (per learner and topic), `jobs`, `audit_log`. Synthetic seed: 8,000 questions across 10 topics and 3 difficulties, 4 demo identities, 4,000 historical attempts for the heavy learner.
- **APIs:** `GET /health`, `GET /api/meta`, `GET /api/questions` (topic, difficulty, `q`, limit/offset, TTL cache on browse), `GET /api/questions/{id}`, `POST /api/questions` (admin), `POST /api/sessions`, `GET /api/sessions/{id}` (owner), `POST /api/sessions/{id}/answers` (owner), `GET /api/progress` (learner, own), `GET /api/jobs/{id}` (owner or admin), `GET /api/review/summary` (reviewer/admin, aggregate only), `GET /api/audit` (reviewer/admin), `GET /api/bench/search` (live measurements), `GET /docs` (OpenAPI).
- **Auth tokens (synthetic):** `maya`/`devon` learners, `reviewer`, `admin`; the page embeds the synthetic demo tokens for the buttons. Unknown or missing bearer tokens return 401 with `WWW-Authenticate: Bearer`.
- **Background jobs:** `enqueue_job` deduplicates pending jobs per key (`rollup:<learner_id>`), the worker thread claims due jobs with a conditional `UPDATE`, records `attempts` and backoff `run_after`, and marks `done` or `failed`. Tests drive `drain_jobs(now=...)` with an injected clock; nothing sleeps.
- **Mastery:** recency-weighted accuracy per topic; weight is `1 / (1 + days_old / 30)`, sums use `math.fsum`. This is a simple, explainable formula, not a validated learning-science model.
- **Measurement honesty:** timings use `time.perf_counter()` over 60 alternating runs (10–200 via `?runs=`), after 5 warm-up runs; both query paths are checked to return the same row ids; the page shows the raw plans. The cache benchmark times a database read against an in-memory lookup. The background benchmark times a full inline rollup against `enqueue_job` returning.
- **Limits:** SQLite file in `/tmp` with WAL for the demo; state resets on restart; no pagination totals; rate limiting and password login are out of scope; the seed data and mastery weights are synthetic.
