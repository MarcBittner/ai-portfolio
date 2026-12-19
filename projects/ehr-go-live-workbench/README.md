# ehr-go-live-workbench

**Live:** https://ehr-go-live-workbench.demo.tanglement.ai

A deployment engineer's workbench for putting an AI phone agent into a medical practice. Three invented practices each send a scheduling feed from their EHR (HL7 v2 messages). You connect the feed, rehearse the agent against it, find what is wrong, fix it, and pass a go-live gate that refuses to open while any blocking check fails. Every practice starts with two real problems, found from the data the way you would find them in the field. All practices, patients, payers, phone numbers and figures are invented.

![Connect step: a 33-message feed, one message traced stage by stage, the Normalize stage red](docs/screenshot.png)

## Try it (about four minutes)

1. **Overview.** Pick a practice (Lakeshore Digestive Health to start) and press the guided walk.
2. **Scope.** Appointment types, payer rules, and the questions to ask on a scoping call.
3. **Connect.** 3 of 33 messages are handled correctly. Click one: the trace shows the Normalize stage reading `202612280900` as UTC, so a 9 AM colonoscopy lands at 3 AM. Edit the message in the box and send it through the same pipeline (delete SCH-2 and get an `ACK AE` with an `ERR` segment).
4. **Rehearse.** Six scripted patient calls. S2 fails because the agent reads the visit back at the wrong hour; S6 fails because a colonoscopy was booked with no prior-authorization task. Every tool call is shown.
5. **Debug.** Two field tickets. Press **Apply fix and replay**; the evidence line goes from "28 of 28 messages affected" to "no message is affected".
6. **Go live.** All blocking checks green, then the go-live record (evidence, config changes, rollout plan, owners). **Run the self-test** for eight invariants checked live.
7. **Field patterns.** Which problems recur across deployments and what each became.

Maple (two patient identifiers, an unmapped visit type) and Harbor (insurance in a custom Z-segment, no nurse line) fail in different places, so the same walk teaches different things.

## What is real and what is not

Real, in code: an HL7 v2 parser (delimiters, repetitions, escape sequences, MSH numbering), ACK builder with ERR locations, structural validation, time-zone and DST handling, FHIR R4 Appointment and Patient mapping with an OperationOutcome validator, the call policies, the gate, the self-test. Per-message timings are measured with `perf_counter_ns` on the server you are talking to.

Invented: the practices, patients, payers, schedules, the earlier-deployment history, and the EHR "vendor" flavours (each is a style, not a claim about any product). The language layer in a call (`agent.understand`) is a small rules engine standing in for a model, behind a single function. Nothing a patient hears is decided by it: identity, visit type, coverage, prior authorization, refill limits and clinical escalation are code reading the practice's configuration.

## Architecture

```
HL7 v2 feed ──> hl7.parse ──> validate + ACK ──> normalize(cfg) ──> match patient ──> map visit type ──> FHIR Appointment ──> validate
                                                     ▲                                                        │
 practice configuration (time zone, MRN authority, insurance source, visit-type map, prior-auth list, escalation) ┘
                                                     │
        calendar built from the feed ──> agent tools (find_patient, eligibility, search_slots, fhir_create_appointment, escalate_clinical)
                                                     │
                     scenarios ──> gate (G1..G8) ──> go-live record        tickets = detectors over the same runs
```

| Part | File |
|---|---|
| HL7 parser, escaping, ACK, structural validation | `src/golive/hl7.py` |
| Invented practices, patients, calendars and the feed each sends | `src/golive/world.py` |
| Pipeline stages, FHIR mapping and validation, feed runner | `src/golive/pipeline.py` |
| Agent tools, call flows, scenarios | `src/golive/agent.py` |
| Tickets, gate, history, per-visitor state | `src/golive/ops.py` |
| Self-test invariants | `src/golive/selftest.py` |
| HTTP API and the one-page UI | `src/golive/api.py`, `src/golive/static/index.html` |

## Why it is built this way

- **Trace, then bisect.** A silent data problem is found by following one message through stages until the output stops matching the EHR. The trace is the product; the fix is one setting.
- **A fix must be replayable.** A ticket is open while a detector over real runs finds affected messages or a failing call; it closes only when a replay is clean, not when someone clicks.
- **The gate is server-side.** `POST /golive` returns 409 while any blocking check fails. The button being disabled is cosmetic.
- **Code decides, the model talks.** Anything with clinical or financial consequence is a policy in code, tested by scenarios whose expected outcome is written down before the run.
- **Configuration is data.** The next practice is a new configuration, not new code. Recurring problems become checks (see Field patterns).
- **Fuzzing found a real bug.** Corrupting 300 messages made the normalizer raise on an impossible date; it now returns a rejected stage instead. The test stays in the self-test.

## Trade-offs

- State is in memory, one private session per browser, capped at 500 sessions, and resets on restart. A real tool would keep configurations and runs in a database with an audit trail.
- The interface is synchronous and the feed is 33 messages. Throughput, retries, ordering and deduplication of a real MLLP stream are not modelled.
- Eligibility, scheduling and FHIR write-back are simulated in process; there is no network call to an EHR or a payer.
- The FHIR validator checks what this workflow needs (references, required elements, value set for status, start before end), not the full R4 profile.

## Run it

```bash
cd projects/ehr-go-live-workbench
pip install -e ".[dev]"
PYTHONPATH=src uvicorn golive.api:app --port 8080
pytest -q && ruff check src tests
```

Python 3.11, FastAPI, standard library for everything else. No database, no keys, no network calls.
