# mission-requirements-extraction-desk

Planning a satellite mission starts with documents: a concept of operations, a payload interface sheet, an email thread. They disagree, hedge and leave things out, and someone pulls the numbers out by hand before any design work starts. This page does that pull, shows the line each number came from, sends every conflicting, vague or missing field to an engineer, and sizes a spacecraft bus only once all of them are settled.

**Live:** https://mission-requirements-extraction-desk.demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **Wildfire thermal imager** opens already extracted. Four fields are confirmed. Mass is a *conflict* (18 kg in one document, 21.5 kg in another) and power is *unclear* ("about 45 W").
2. There is no bus design yet, only the questions to send back to the customer.
3. For mass, press **use 21.5 kg**, then **Settle**. For power, press **use 45 W**, then **Settle**. The sizing appears: the small bus fails on mass, power, pointing and downlink; the medium bus fits. Press **Approve this baseline** and read the review log.
4. **Early agency inquiry:** most fields are missing, so the page writes the follow-up questions and designs nothing.
5. Under **Try to fool the checker**, press *Peak power passed off as orbit average* and *A quote that is in no document*. Both are rejected.
6. Edit any document and press **Extract requirements** again. Press **Ask the model too** to have a model propose values for the unsettled fields; code checks each quote against its document.

## Why it is built this way

- A wrong mass or power number found after the bus is chosen costs a redesign. So "I don't know" is a normal answer, and a person settles it with a reason that is kept.
- A model value counts only if its quote is really in the named document and the quote really says that number about that field. A model never settles a field on its own.
- Sizing is plain arithmetic with a 20% margin on mass and power, so an engineer can check every line.

## Run it locally

```bash
cd projects/mission-requirements-extraction-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn mreq.api:app --port 8080
PYTHONPATH=src python -m mreq.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model too". Everything else works without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 192 MB container, `GET /health`, `$PORT`.
- **Extraction** (`extract.py`): per-field patterns for number and unit, split by sentence. Statuses are *confirmed*, *conflict*, *unclear* (hedged or a range) and *missing*. The patterns cover the phrasing in the sample documents and close variants; free-form prose they miss shows up as *missing* and goes to a person.
- **Verifier:** the quote must occur in the named document, contain the value with the field's unit, and be about that field (peak power does not count as orbit average power).
- **Sizing** (`design.py`): three made-up buses checked on mass, power, pointing, downlink, altitude and design life; the smallest that passes is chosen.
- **Eval** (`evaluate.py`): hand labels for 18 fields across three missions, four wrong proposals and one sizing case, reported per class. It runs on the rules path, so it measures the rules and the verifier, not a model.
- **Model:** the shared gateway answers from free models, then a small CPU model; the page names which tier answered, and keeps the rules result when the reply is unusable.
