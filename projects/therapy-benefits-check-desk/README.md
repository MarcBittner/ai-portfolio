# therapy-benefits-check-desk

Before a therapy practice sees a new patient, someone has to find out what the plan covers: is it active, what is the copay, how many visits are left, does it need prior authorization. This page reads an insurance card, the insurer's benefits page and the intake note, gives every field a confidence based on its evidence, files the check when all of it holds up, and hands it to a person with the exact questions to ask when it does not.

**Live:** https://therapy-benefits-check-desk.demo.tanglement.ai · all patients and plans are made up; filing is simulated.

## Try this (about three minutes)

1. **The card is out of date** (opens first). Press *Check benefits*. The card says $20 and the insurer page says $40, so the copay is shown as unknown and the check goes to a person. Type `40` as the answer from the call, press *Confirm*, then file it.
2. **"Authorization may be required".** The page hedges, so the agent does not turn it into a yes or a no.
3. **Authorization required.** A clear yes: the check files and opens the prior authorization packet, showing which document is still missing.
4. **Terminated, but there is a second plan.** The plan on the card has ended; the intake note mentions another one, which is surfaced before anyone bills the wrong insurer.
5. Press **Check, with a model second read** on any case. A small shared model reads the same documents. Code checks each quote it gives; it can send a field to a person but cannot raise a confidence or fill in a value.
6. Edit any document and run it again.

## Why it is built this way

- A wrong copay or a missed authorization becomes a denied claim. An unknown field costs one phone call. So the agent says unknown rather than guessing.
- Confidence comes from evidence the front desk can see (two sources agree, only on the card, the wording hedges, a character is unreadable), not from a model's opinion of itself.
- The reader is versioned and scored. The page compares a naive first-match version with the live one on the same labelled cases, and the release gate fails if the live one ever files a check that needed a person. The cases are hand-written: this catches regressions, it does not measure accuracy on real documents.

## Technical details

FastAPI and one static page; state is in memory.

```bash
cd projects/therapy-benefits-check-desk
pip install -e ".[dev]"
uvicorn benefits.api:app --port 8080
LLM_GATEWAY_URL=http://localhost:8081 uvicorn benefits.api:app --port 8080   # with the model second read
python -m benefits.evaluate     # exits 1 if the gate fails
pytest -q
```

- `src/benefits/extract.py`: field readers, confidence rules, routing.
- `src/benefits/model.py`: versioned prompt and the quote check.
- `src/benefits/evaluate.py`: the two-version comparison and gate.
- The card photo is represented by its text; there is no OCR step and no live insurer website in this demo.
