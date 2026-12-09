# eligibility-271-plain-english-desk

A dental clinic's eligibility check comes back from the payer as X12 271 segments, which nobody at a front desk can read and a language model reads wrongly in a quiet way: the percentage on a coinsurance segment is what the patient pays, not what the plan pays. This page takes a simplified 271 response, lets a model write the benefit summary as structured fields, and has code parse the same segments and reject any number the segments do not support. Filing to the patient record is simulated.

**Live:** https://eligibility-271-plain-english-desk.demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **Active PPO, deductible partly used.** Press "Run it": the plan pays 100% preventive, 80% basic and 50% major, $20 of deductible remains, $1,180 of the annual maximum is left. The front-desk steps quote the patient $56 for a $200 filling (deductible first, then the plan's share). Press the file button.
2. **Percent is what the patient pays.** The patient coinsurance is 40% on basic, so the plan pays 60%. Under "Bad proposals", press *Read the patient's 40% as the plan's 40%* and see it rejected.
3. **Coverage terminated.** An inactive response produces no benefit numbers and a call flag.
4. **Annual maximum without a remaining amount.** The payer sent the limit but not what is left; the summary must say "not reported" and ask for a payer call. *Invent the remaining maximum* is rejected.
5. **Payer rejected the request.** AAA 72 (invalid subscriber ID): the page abstains and says what to fix.
6. Press **Ask the model first** on any case to see the shared small model propose the summary; code verifies it, and the page says which model answered.

## Why it is built this way

- EDI is a standard with sharp edges; the safe place for the meaning of a segment is code, and the model is the writer, not the reader of record.
- A wrong coverage number costs the clinic a claim; a null with a call flag costs a phone call. Unknown stays unknown.
- The summary is machine-checkable, so it can be stored next to the 271 it came from.

## Run it locally

```bash
cd projects/eligibility-271-plain-english-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Parser** (`domain.py`): EB01 1 active / 6 inactive; EB06 29 means remaining; EB08 on EB*A is the patient's coinsurance; AAA 72 aborts; DTP 349 is the termination date. Service types 41 preventive, 25 basic, 27 major (a simplified subset, not the full code set).
- **Verifier:** coverage, the three plan shares, deductible remaining, annual maximum remaining and the call flag must equal the parsed values.
- **Eval:** 10 checks (5 cases, 5 hand-made wrong summaries), `python -m gate.evaluate`.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered, and falls back to the deterministic answer when the reply is unusable or fails verification.
