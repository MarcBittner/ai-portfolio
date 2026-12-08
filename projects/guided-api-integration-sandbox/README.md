# guided-api-integration-sandbox

A practice ground for the engineer who gets a customer live on a background-screening API. Pick a fictional customer and it draws the workflow (API calls, webhooks, data flows), checks the customer's HR-system worker records, submits candidates to a mock screening API, delivers signed webhooks with retries to a receiver you can break on purpose, then finds what went wrong and says who has to fix it.

**Live:** https://guided-api-integration-sandbox.demo.tanglement.ai  (fictional customers, fictional data)

## Try this (about 3 minutes)

1. **Kickoff plan.** Pick *RideCo* (hosted flow) and press *Build the kickoff plan*. You get the workflow map, risks that each quote the customer sentence behind them, six implementation phases with owners, and a follow-up note. Switch to *CareWorks*: the custom job profiles are flagged "escalate to senior architect".
2. **Map HCM records.** Nested worker records become candidate payloads. A record with only a work email, a missing state, an unknown job profile or a package the account does not have is rejected with the reason; a US-style date is fixed and flagged.
3. **Run the sandbox.** Leave the receiver fault on `stale_secret` and press the button. Candidates are submitted, events are signed, every delivery attempt is listed, and the platform status is set beside what the customer's system ended up with. Try `slow_receiver` and `late_retry` too.
4. **Diagnose and query.** Press *Diagnose*: the fault, the event ids that prove it, the fix, and whether to escalate. Run the sample SQL queries. Edit the log in the box and diagnose again; remove the fault and it says the log is clean, not "something found".
5. **Eval.** Per-fault-class precision and recall on hand-labelled logs, including retries that are healthy and must not be flagged.

Tick the optional box to let the shared free model word the plan note and the diagnosis. The page says which model answered, and says so when its answer was rejected.

## Why it is built this way

- **The code decides, the model words it.** Signatures are really computed and verified (HMAC), faults come from rules over the delivery log, and the plan comes from the customer profile. A model sentence is kept only if every event id and number it cites exists.
- **Failures are reproducible.** The clock is simulated, so each fault gives the same log every time and there is nothing to wait for.
- **Escalation is explicit.** Non-standard mappings and large dead-letter backlogs are marked for a senior architect instead of being guessed.
- **Works offline.** No key is needed; the eval and tests run on the rules.

## Run locally

```bash
cd projects/guided-api-integration-sandbox
./run.sh setup && ./run.sh serve    # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic, in-memory SQLite, static page with no build step. Container: `Dockerfile`, listens on `$PORT`, `GET /health`, writes nothing to disk.
- `signing.py`: `t=<ts>,v1=<hmac-sha256 of "ts.body">` header, constant-time compare, 300 s tolerance.
- `hris.py`: maps the nested worker record to `{external_id, first_name, last_name, email, dob, work_location, package}`; error, warn and escalate severities; package must be enabled on the account.
- `sandbox.py`: a run submits mapped candidates, creates `report.created / processing / completed` events, and delivers each with up to four attempts (0 s, 60 s, 6 min, 36 min). Four receiver behaviours: healthy (idempotent), `stale_secret` (401, dead letters), `slow_receiver` (timeout after the work was applied, retry applies it again), `late_retry` (503s, older event arrives last and overwrites). Tables `candidates, reports, events, deliveries` back a SELECT-only console (`query_only`, one statement, row cap, op budget).
- `diagnose.py`: rules for `stale_secret`, `signature_mismatch` (recomputes the HMAC with the current secret), `duplicate_side_effect`, `out_of_order`, `dead_letter`, `transient_retry`. Dead letters of three or more events, or two independent high faults, set `escalate`.
- `plan.py`: workflow maps for hosted, embedded and HCM flows; risks from sentence patterns, each carrying its quote.
- `evaluate.py`: 12 hand-labelled delivery logs and 7 worker records; exact-match gate. The logs are authored independently of the sandbox, so the diagnoser is scored on cases it did not generate.
- LLM: `llm.py` calls the shared gateway (`LLM_GATEWAY_URL`) with a short token budget; `offline` tier answers are treated as no model. Limit reached (HTTP 429) falls back to the rules text.
