# participant-contact-consent-gate

When AI agents run outreach for a research team, the hard part is not writing the message. It is deciding, every single time, whether this agent may contact this person on this channel right now. This page is that decision point. A request comes in (which customer the agent works for, whose participant it is, what consent is on file and how fresh it is, the channel, when the person was last contacted, how many contacts the customer has made today) and the answer is allow, deny or defer, with the rule that decided it. A model may propose the verdict; code recomputes it and rejects any proposal that contacts someone it should not. Sending is simulated.

**Live:** https://participant-contact-consent-gate.demo.tanglement.ai · all customers and people are made up.

## Try this (about three minutes)

1. **Opted-in participant, email.** Press "Run it": every rule passes, allowed, with the audit record that would be written. Press "Record decision (simulated)".
2. **Consent was revoked.** The study is a good fit and the answer is still deny (R3).
3. **No consent record found.** A sync gap. The gate cannot prove consent, so it denies (R2): it fails closed.
4. **Consent says granted but the data is 3 hours old.** Same rule, same result: stale consent is not consent.
5. **A participant from another customer.** Denied by tenant isolation (R1) even though consent is valid.
6. **The daily limit is used up.** Not a refusal: the request is deferred to tomorrow (R6).
7. **Contacted exactly 30 days ago.** Allowed; the rule says within 30 days.
8. **Bad verdicts.** Eight wrong answers (allow a revoked contact, allow when no record exists, trust stale data, allow across customers, text an email-only contact, deny instead of defer, count day 30 as inside the cooldown, cite the wrong rule). Each is rejected with the reason.

## Why it is built this way

- Enforcement is deterministic code with a fixed rule order, so the same request always gets the same answer and the audit record names one rule.
- Missing or stale data is treated as "no", not "probably yes". The gate holds when its inputs cannot be trusted.
- Where an agent is the caller, the model's judgement is a proposal and never the enforcement: a confident but wrong "allow" is caught by the same check that would catch a bug.
- A refusal says what the agent should do next, so it can recover without a person.

## Run it locally

```bash
cd projects/participant-contact-consent-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`), first failing rule decides: R1 tenant mismatch, R2 consent record missing or synced more than 60 minutes ago, R3 consent not granted, R4 channel not consented, R5 last contact fewer than 30 days ago, R6 customer at 200 contacts today (defer). Otherwise R0 allow.
- **Verifier:** the verdict and the cited rule equal the recomputed values.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered, and falls back to the computed verdict when the reply is unusable.
