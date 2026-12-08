# payer-call-agent-desk

A desk for an AI agent that phones health plans for a clinic: it works the plan's phone menu, talks to the representative, gives only the identifiers it is asked for, keeps patient data away from the language model, files the outcome of the call (claim status, eligibility, prior authorization), and hands any call it is unsure about to a person instead of filing it.

**Live:** https://payer-call-agent-desk.demo.tanglement.ai  (fictional clinic, patients and plans; the phone line is simulated)

## Try this (about 3 minutes)

1. **A clean call.** On *Place a call*, press *1. A clean call*. The agent reads the menu text it hears and presses the option for claim status (not the claim-appeals one next to it), keys in the clinic's NPI and the member ID, waits on hold (a logical clock, no real wait), then talks to the rep. The rep asks for the patient's name and date of birth, and the agent gives exactly those. The outcome table shows the filed values, a reference number, and that it was auto-filed.
2. **What the model may see.** Panel 3 is the transcript after redaction: names, dates of birth, member IDs and claim numbers are replaced by tokens, while amounts, codes and reference numbers stay because the outcome needs them. Tick *also let a free model read the redacted transcript* to run the model on it; the page says which model answered, rejects any value that does not appear in the call, and never lets the model overwrite what the rules found.
3. **The rep asks for a Social Security number.** Press *2*. The agent declines, offers the member ID, and the call still completes. "No active coverage" is read as inactive, not active.
4. **The trap.** Press *3*. The rep says "It has not been denied. The claim is pended." A keyword reader sees "denied". The call is held for a person with the reason shown, and is not filed.
5. **Paste your own call** (tab 2), then **Eval** (tab 3): 12 labelled calls across three plans and three call types, per-plan and per-call-type accuracy, how many auto-filed calls were right, how many wrong calls the review queue caught, and how many identifiers leaked into the model view.

## Why it is built this way

- **Code decides, the model reads.** Navigation, identity release, redaction, filing and routing are tested code. The model only reads the redacted transcript and proposes values; a value is kept only if it has the right shape and appears in the call, and a disagreement with the rules sends the call to a person.
- **Wrong is worse than slow.** A claim status filed wrongly costs a clinic more than a call a person finishes. The gate is "every auto-filed call is right and every wrong call is held", not average accuracy.
- **Minimum necessary.** The agent says it is automated, answers only the identifiers asked, refuses an SSN, and the model never sees the patient.
- **Voice turns are templates.** A spoken turn has to answer in under a second; a model on a small CPU lane cannot. Turns are templates plus checks; the model works after the call. The latency panel is a simulated budget, not a live-audio measurement.
- **Works offline.** No key is needed. Tests and the eval run on the rules.

## Run locally

```bash
cd projects/payer-call-agent-desk
./run.sh setup && ./run.sh serve    # http://127.0.0.1:8057
./run.sh test && ./run.sh lint && ./run.sh eval
```

## Technical details

- **Stack.** Python 3.11, FastAPI, one static page, no database. Container is non-root, listens on `$PORT`, `GET /health`, 192 MB.
- **Phone menus** (`data.py`, `ivr.py`). Three fictional plans: a keypad menu, a speech menu, and a deep keypad tree with a recording-consent gate and a Spanish distractor. The graph belongs to the plan; the navigator sees only the prompt text, splits it into "press N for ..." options, scores each against the call goal (penalising member, new, submit, appeal, payment, repeat), speaks the best phrase on speech menus, and answers collect prompts (NPI, member ID, date of birth) from what it is allowed to hold. A prompt that asks for data it lacks ends the call as a flagged failure.
- **Call** (`agent.py`). Scripted rep per scenario; agent turns are templates. `identity_turn` releases only the fields the rep names and declines SSN. Timings come from a logical clock.
- **Redaction** (`redact.py`). Known identifiers for the call (name parts, date of birth in six spoken and numeric forms, member ID with optional spaces or dashes, claim number, NPI) plus pattern fallbacks for pasted text (SSN, phone, member-ID shape, dates after a birth cue, names after "patient"). Letter-by-letter ID runs are redacted unless they follow a reference or authorization cue. `leaks()` checks the output against every known value.
- **Extraction** (`extract.py`). Rules read only the rep's lines: status keywords with a conflict check (two different status words raise a flag), money in digits or words, spelled-out ids squashed (`N W 7 7 3` to `NW773`), dates, denial codes, next step with a fixed priority, corrections where the last value wins. The model prompt asks for one JSON object with the call type's fields; `validate_model` drops values with a wrong shape, a value outside the allowed list, or text not found in the call. `decide` lets the model fill a blank but never override a rule value; any disagreement, conflict or missing required field holds the call.
- **Model path.** Shared gateway at `LLM_GATEWAY_URL` (`llm.py`); the page shows the gateway's tier label, and says when a reply was rejected. A limit reply (429) is shown as such.
- **Eval** (`evaluate.py`). 12 calls, 3 plans x 3 call types, each field hand-labelled. The gate: every auto-filed call exact, every wrong call held, zero identifiers leaked, field accuracy at least 0.90. One call (`su-claim-pending`) is wrong on purpose for the keyword rules; the gate passes only because the review queue holds it.
- **Tests.** `tests/` (pytest) cover money and date parsing, every phone menu, the SSN refusal, redaction on each call, extraction edge cases, model validation and the merge rule with a stubbed gateway, and the API.
