# ai-usage-sensor-risk-pipeline

Employees use AI tools nobody listed: a chat site in a browser tab, a coding agent on a laptop, a notes app that syncs to a cloud model. This demo shows the back end that makes sense of it. Sensors on the endpoint report what they see; an event-driven pipeline turns each event into three things: an **inventory of AI applications** per tenant, a **risk score**, and a **real-time decision** (allow, coach or block) that follows that tenant's policy.

**Live:** https://ai-usage-sensor-risk-pipeline.demo.tanglement.ai (fictional companies, apps and users; the events are synthetic).

## Try this (about 3 minutes)

1. **A clean prompt to an approved app.** Allowed, risk 0. The four pipeline stages show their own timing.
2. **A credential pasted into an unapproved coding tool** (strict tenant). Blocked. The stored payload shows `[AWS_ACCESS_KEY]`, never the key.
3. **The same paste under the other tenant's policy.** The tool is approved there, so the decision drops to coach. Same event, same code, different policy.
4. **An AI app nobody listed.** Found from the traffic shape alone: a completion-style path, `messages`/`model` request fields and an assistant-style page. It lands in the inventory as unlisted.
5. **Traffic it cannot judge.** One weak signal is not enough. The pipeline says so and routes it to a reviewer. With the checkbox on, a free hosted model is asked; its JSON answer is accepted only if it is valid and uses a known category, and the page labels which model answered.
6. **Replay all 14 events** and read the two tenants' inventories side by side: users, events, highest risk, approved or not, and how each app was found.
7. **Eval.** The pipeline against a host-list-only baseline on 14 labelled events: the baseline misses unlisted apps, never blocks, and never sees a payload.
8. **Throughput.** Events per second and p95 per event on this small box.

"Coaching note" asks the model to reword the scripted coaching text. The text is kept only if it is short, reads as a note (no letter greeting or fill-in placeholders) and repeats none of the sensitive data; otherwise the scripted text is shown and the page says why.

## Why it is built this way

- **The decision path has no model in it.** Detecting data, scoring and deciding are code, so they are fast, tested and reproducible. A model is used only where code runs out (ambiguous traffic) and for the wording of a coaching note, and it can only choose from known labels.
- **Payloads are redacted before they are stored.** Findings (secrets, personal data) are recorded by kind; the raw value never reaches the store, the trace or the model.
- **Policy lives with the tenant.** Thresholds and approved apps are per tenant, and every store is partitioned by tenant, so one customer's events cannot show up in another's inventory.
- **Stages talk over a bus.** Each stage reads one message and emits the next, so it can move behind a real queue (Kafka, SQS) without a rewrite.
- **Honest limits.** One Python process, in-memory state, a hand-written signature list and 14 labelled events. The eval proves the logic, not coverage of the real AI app landscape. The browser and desktop sensors are represented by the event they would send, not shipped as code.

## Run locally

```bash
cd projects/ai-usage-sensor-risk-pipeline
./run.sh setup
./run.sh serve     # http://127.0.0.1:8052
./run.sh test
./run.sh eval      # exits 0 when the pipeline passes its gate and the baseline does not
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page; in-memory state, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB (`oracle.conf`).
- `detect.py`: regex findings (cloud key, private key block, bearer token, SSN, email, Luhn-checked card), `redact()`, and `classify()`: signature match on host or desktop process, then a points score from path, request fields and page naming (at least 3 points is AI, 1 to 2 is ambiguous, 0 is not AI). Ambiguous goes to the model if enabled, else to review.
- `pipeline.py`: `Bus` (topic to handlers), stages `normalize`, `classify`, `score`, `decide`, `record`, each timed in microseconds. Score = unlisted 35 or unapproved 30, secret 60, personal data 35, +10 if moved by paste or upload, capped at 100; per-tenant `coach_at` and `block_at`. Decisions kept per tenant, last 500. `bench()` replays the samples for events per second.
- `coach.py`: model wording with `validate()` (5 to 45 words, none of the payload, no key patterns, no placeholders or letter framing) and a scripted fallback.
- `evaluate.py`: seven checks, all at a bar of 1.0: AI recall, AI precision, app accuracy, decision accuracy, abstains when unsure, no raw secret stored, tenant isolation. Offline and identical every run.
- `llm.py`: shared gateway client (`LLM_GATEWAY_URL`); offline on any error; rate-limit responses are surfaced and never retried.
- Tests: `tests/` (every labelled event, redaction, Luhn, same event under two policies, tenant isolation, nothing raw stored, inventory counts, model accept and reject paths, coach validator, eval gate, API validation). CI: `projects-ci`.
