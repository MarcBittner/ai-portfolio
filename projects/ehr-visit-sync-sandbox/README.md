# ehr-visit-sync-sandbox

A practice ground for the engineer who connects a scheduling platform to a home-health agency's EHR. Pick a fictional agency and it draws the integration (FHIR subscription, or HL7 v2 messages through an interface engine), turns FHIR `Appointment` JSON and HL7 `SIU` messages into one visit payload, replays the EHR's change feed into a receiver you can break on purpose, then finds what went wrong and says who has to fix it.

**Live:** https://ehr-visit-sync-sandbox.demo.tanglement.ai  (fictional agencies, fictional data)

## Try this (about 3 minutes)

1. **Integration plan.** Pick *Pinecrest* (older EHR, HL7 v2) and press *Build the kickoff plan*. You get the integration map, risks that each quote the customer sentence behind them (zone-less times, thin vendor documentation), six phases with owners and a follow-up note. Switch to *Harborview*: the custom visit codes are flagged "escalate to integrations lead".
2. **Map EHR visits.** FHIR Appointments and an HL7 SIU message become the same payload. A visit with no patient, a clinician NPI that fails its check digit, an unknown visit code or a code the agency does not use is rejected with the reason. A time with no UTC offset is converted using the agency's zone and flagged so someone confirms it with the vendor.
3. **Replay the change feed.** Leave the receiver fault on `stale_secret` and press the button. Visits are loaded, schedule changes are signed and delivered, every attempt is listed, and the platform's status is set beside what the agency's dispatch screen ended up with. Try `slow_receiver` (a cancellation applied twice) and `late_retry` (a cancelled visit comes back as rescheduled, so a clinician is sent).
4. **Diagnose and query.** Press *Diagnose*: the fault, the event ids that prove it, the fix, and whether to escalate. Run the sample SQL queries. Edit the log in the box and diagnose again; remove the fault and it says the log is clean, not "something found".
5. **Eval.** Per-fault-class precision and recall on hand-labelled logs, including retries that are healthy and must not be flagged, and the record-mapping cases.

Tick the optional box to let the shared free model word the plan note and the diagnosis. The page says which model answered, and says so when its answer was rejected.

## Why it is built this way

- **The code decides, the model words it.** Signatures are really computed and verified (HMAC), faults come from rules over the delivery log, and the plan comes from the agency profile. A model sentence is kept only if every event id and number it cites exists.
- **Failures are reproducible.** The clock is simulated, so each fault gives the same log every time and there is nothing to wait for.
- **Unmapped is better than guessed.** An unknown visit code or a bad NPI stops the record and names the reason; nothing is silently coerced into the closest value.
- **Escalation is explicit.** Non-standard mappings and large dead-letter backlogs are marked for the integrations lead instead of being guessed.
- **Works offline.** No key is needed; the eval and tests run on the rules.

## Run locally

```bash
cd projects/ehr-visit-sync-sandbox
./run.sh setup && ./run.sh serve    # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic, in-memory SQLite, static page with no build step. Container: `Dockerfile`, listens on `$PORT`, `GET /health`, writes nothing to disk.
- `ehr.py`: `_fhir_fields` reads participant references and `serviceType`; `_hl7_fields` reads `SCH` (placer id, reason code, timing quantity), `PID-3` and `AIP-3`. `npi_valid` runs the Luhn check with the 80840 prefix. Visit codes `SN PT OT HHA` map to visit types; an unmapped code is `escalate`, a code outside the agency's enabled set is an error. Times without an offset are taken as agency local time (UTC-8 in this demo) and flagged `naive_time`.
- `sandbox.py`: a run loads mapped visits and creates `visit.scheduled / visit.rescheduled / visit.cancelled` events, delivered with up to four attempts (0 s, 60 s, 6 min, 36 min). Four receiver behaviours: healthy (idempotent), `stale_secret` (401, dead letters), `slow_receiver` (timeout after the work was applied, retry applies it again), `late_retry` (503s, an older event arrives last and overwrites). Tables `visits, appointments, events, deliveries` back a SELECT-only console (`query_only`, one statement, row cap, op budget).
- `signing.py`: `t=<ts>,v1=<hmac-sha256 of "ts.body">` header, constant-time compare, 300 s tolerance.
- `diagnose.py`: rules for `stale_secret`, `signature_mismatch` (recomputes the HMAC with the current secret), `duplicate_side_effect`, `out_of_order`, `dead_letter`, `transient_retry`. Three or more dead-lettered events, or two independent high faults, set `escalate`.
- `plan.py`: integration maps for FHIR, HL7 and hospital-export agencies; risks from sentence patterns, each carrying its quote.
- `llm.py`: optional OpenAI-compatible gateway client (`LLM_GATEWAY_URL`); offline when unset or when a call fails.
- Tests: `pytest -q` covers the mappers (including the HL7 parser and NPI check), every receiver fault, the SQL guard, the API and model-output validation. Lines and shapes are synthetic; no real patient data is used or modelled.
