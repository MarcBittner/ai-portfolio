# loan-income-extraction-abstain-gate

When income is pulled from a few hundred pages of pay stubs for a loan file, a missing number sends the file to a person, but a wrong number approves or denies a loan on bad data. This page reads one pay stub twice (the page's text layer and an OCR pass), lets a model propose the income fields, and has code accept a figure only when both reads give the identical number and the stub's own arithmetic holds (year-to-date against gross times pay period). Anything else must be null, with a flag and a queue note. Passing fields on is simulated.

**Live:** https://loan-income-extraction-abstain-gate.demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **A clean biweekly stub.** Press "Run it": both reads agree, year-to-date fits 13 periods, monthly income is 6,250.01 (26 periods a year, divided by 12). Press the pass button.
2. **A scanned stub where the reads disagree.** 2,884.62 against 2,834.62. The gross pay is null, income is null, the flag is *reads-disagree*, and the underwriter queue says to re-scan. Under "Bad proposals", press *Pick the text-layer figure when the reads disagree*: rejected.
3. **Reads agree, year-to-date does not.** A bonus or second job inflates year-to-date; period gross alone is not salary, so no income is produced. *Compute income although YTD does not fit* is rejected.
4. **Semi-monthly stub.** 24 periods a year; *Use 26 periods for a semi-monthly stub* is rejected, as is *Multiply a biweekly stub by 2*.
5. **A photo of a stub, nothing legible.** The page abstains and routes it to a person.
6. Press **Ask the model first** on any case to see the shared small model propose the fields; code verifies it.

## Why it is built this way

- The cost of the two errors is not symmetric, so the verifier makes null a first-class answer and refuses a plausible number that only one read supports.
- Two independent reads are a cheap check that catches the digit errors OCR makes; the stub's own year-to-date line is a free second check on the arithmetic.
- Each page is a separate verified step, so a failure on page 40 does not redo pages 1 to 39. The durable-run mechanics (saved steps, resume after a killed worker) are shown in the durable-agent-run-sandbox demo in this repo.

## Run it locally

```bash
cd projects/loan-income-extraction-abstain-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): a figure counts only when the text layer and the OCR pass print the same digits; YTD must be within 1% of gross times the pay period number; periods per year weekly 52, biweekly 26, semi-monthly 24, monthly 12.
- **Verifier:** each field appears in both reads, equals the agreed value or null, monthly income equals the recomputed value, flags match.
- **Eval:** 10 checks (5 cases incl. one abstain, 5 wrong extractions), `python -m gate.evaluate`.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered, and falls back to the deterministic answer when the reply is unusable or fails verification.
