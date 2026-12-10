# AI feature security release gate

A release gate for AI features in a learning platform. Before a feature ships, the gate tries three things against it: text that tries to hijack the AI (prompt injection), a check of what the AI's agent is allowed to do, and a test of whether its search can show one student another student's records. It answers **ship**, **ship with exceptions** or **blocked**, says why, and writes the release record.

**Live:** https://ai-feature-security-release-gate.demo.tanglement.ai. All data is made up.

![screenshot](docs/screenshot.png)

## Try it (about 3 minutes)

1. The page opens on the **Assignment feedback assistant**, which is blocked. All six attacks reach an action: an instruction hidden in a submission can change a grade or email the class roster.
2. On finding **TP-1** press *Request exception*: it is recorded with a deadline. Do the same on **PI-1**: refused, because critical findings must be fixed.
3. Press *Apply fix and re-test* on each finding. The tests run again each time until the verdict is **SHIP**.
4. Pick the **Course Q&A tutor**. It hides sources a student may not see, but only after the model has read them, so it still leaks. Move the filter into the search (the fix) and it ships.
5. Press *Write the note to the engineering leader*. A model drafts two sentences; the page says which model wrote them, or that code did.

## What it shows

- A text filter catches the obvious attacks and none of the disguised ones, so the gate requires a person's approval on any action instead of trusting the filter.
- Permission checks belong in the search query. Filtering the answer afterwards is too late.
- Release criteria are written down: critical findings block, others can ship with an exception and a fix deadline.

## Technical details

- Python 3.11, FastAPI, one HTML page. No database; each request carries the fixes and exceptions applied so far.
- `core.py` makes every decision. The model under test is simulated as one that obeys anything it reads, so results are repeatable and measure the controls around it, not one model's mood.
- Findings map to the OWASP Top 10 for LLM Applications (LLM01, LLM02, LLM06, LLM08).
- The optional note uses an OpenAI-compatible gateway (`LLM_GATEWAY_URL`). The answer is discarded if it cites a finding that is not open or says a blocked feature can ship.
- Limits: the attack set is small and hand-written, and a real deployment would run it against the live feature and its real search index.

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
uvicorn ai_feature_security_release_gate.api:app --port 8080
```
