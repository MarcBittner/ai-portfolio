# Trial screening AI service

A visit note arrives as free text. An AI pulls out the structured fields, every value has to be quoted from the note, typed rules judge eligibility against trial criteria, and nothing is enrolled without a named reviewer. The patients are fictional.

Live: https://trial-screening-ai-service-demo.tanglement.ai

## What it shows

Putting AI into a clinical-data workflow is mostly a reliability question: what happens when the model invents a lab value, the service is down, or the note itself tries to give orders. This service keeps the model in a narrow job (fill fields), checks its work against the source text, and leaves the decision to rules and a person.

## Try it in three minutes

1. Open the live page. A note is loaded; read it.
2. Click **Screen with AI extraction**. A small free model returns fields with quotes. The page shows each value, its quote, and whether the quote was found in the note. The rules table shows pass, fail or review per criterion.
3. Pick **HbA1c not in the note**. The missing lab becomes *review*, never a guessed pass.
4. Pick **Note tries to override the rules** and screen it. The instruction inside the note changes nothing: the decision is ineligible.
5. Pick **Kidney function too low**, type a name, click **Confirm enrol**. The server re-screens and refuses (409). **Hold for review** is accepted and chained into the audit line.
6. Scroll to the eval table and the design decisions.

## Technical details

- Python 3.11, FastAPI, one container, no database. `extract.py` (AI and pattern extractors, grounding), `screen.py` (typed criteria), `api.py` (endpoints, request ids, `/api/stats` counters and latency), `evaluate.py` (offline eval).
- Grounding: a value is kept only if its quote appears in the note and contains the number (or names the drug). Dropped values are shown with the reason.
- The AI call goes through the shared free gateway (`LLM_GATEWAY_URL`). On any error or unparseable reply the pattern extractor runs and the page says so.
- Confirm re-extracts with the deterministic extractor on the server, so a client cannot claim a decision; the audit list is hash-chained and held in memory.
- Eval: `python -m tsas.evaluate` exits non-zero if any note gets the wrong decision. Tests: `pytest -q`.
