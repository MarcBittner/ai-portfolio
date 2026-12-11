# Voice AI feature security release gate

A release gate for AI features built on a speech-to-text API. Before a feature ships, the gate tries three things against it: words a caller speaks that try to hijack the AI once speech-to-text turns them into transcript text (prompt injection), a check of what the AI's agent is allowed to do, and a test of whether transcript search can show one customer another customer's calls. It answers **ship**, **ship with exceptions** or **blocked**, says why, and writes the release record.

**Live:** https://voice-ai-feature-release-gate.demo.tanglement.ai. All data is made up.

## Try it (about 3 minutes)

1. The page opens on the **Call summary and follow-up agent**, which is blocked. All six attacks reach an action: a sentence spoken on the call can log a refund in the CRM or email transcripts out.
2. On finding **TP-1** press *Request exception*: it is recorded with a deadline. Do the same on **PI-1**: refused, because critical findings must be fixed.
3. Press *Apply fix and re-test* on each finding. The tests run again each time until the verdict is **SHIP**.
4. Pick **Ask-your-calls Q&A**. It hides sources the user may not see, but only after the model has read them, so one customer's agent still gets another customer's health-related call into the answer. Move the filter into the search (the fix) and it ships.
5. Press *Write the note to the engineering leader*. A model drafts two sentences; the page says which model wrote them, or that code did.

## Why this fits a first security engineer at a voice AI company

- Red teaming of AI features: the audio path is an injection path. Whatever the caller says becomes text the model reads, so the gate attacks through the transcript, not only the chat box.
- Tenant isolation across data paths: the retrieval test runs as users at two customers and counts what reaches the model, which is where cross-customer leaks happen.
- Paved road over review: release criteria are code. Critical findings block, others ship with a recorded exception and a fix deadline, and the release record is audit evidence produced automatically.
- Least privilege for agents: tools the feature does not use, actions taken as a service account, and long-lived tokens are findings with a fix button.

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
uvicorn voice_ai_feature_release_gate.api:app --port 8080
```
