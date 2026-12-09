# browser-agent-change-review-gate

A coding agent wrote a change to a small browser-side signal-collection agent (device signals for bot and fraud detection). This page reviews it. A model proposes the review; code re-derives every finding (rule and line number) from the project's written rules and rejects a review that misses a problem, invents one or gets the verdict wrong. Sending the review is simulated.

**Live:** https://browser-agent-change-review-gate.demo.tanglement.ai · all code shown is made up.

## Try this (about three minutes)

1. **A helper library for a debounce.** Press "Run it": a third-party import (the runtime must be native APIs only) and a leftover `console.log`, each with its line number and the fix to request. Verdict: request changes.
2. **Remote config parsed with eval.** Two findings: `eval` on server text, and a `fetch` with no abort signal.
3. **A probe that can throw.** An awaited `getBattery()` outside try/catch is flagged; the next function, which is guarded, is not.
4. **A debug badge written as markup.** `innerHTML` from a string, and the change is over the minified size budget.
5. **A guarded canvas probe.** Nothing fires; there is nothing to send back.
6. **Bad reviews.** Five wrong reviews (approve code with `eval`, right rule on the wrong line, an invented finding, a missed finding, a blocking import downgraded to a nit). Each is rejected with the reason.

## Why it is built this way

- The reviewer of AI-written code owns its correctness: the rules that decide "block" are plain code that can be run in CI, not a model's opinion.
- A model's review is only useful if it points at the right line, so line numbers are checked, not just rule names.
- Size and footprint are rules too, because an agent that ships to every page load has a byte budget.

## Run it locally

```bash
cd projects/browser-agent-change-review-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): R1 non-relative import, R2 `eval` / `new Function`, R3 `fetch` without a signal, R4 console output (nit), R5 `innerHTML` / `document.write`, R6 minified size over a per-change budget, R7 awaited `navigator` / `screen` probe outside try/catch.
- **Verdict:** any blocking rule means request changes; only R4 means approve with nits; none means approve.
- **Verifier:** findings well formed, lines exist, no invented findings, no missed findings, verdict equals the one the findings imply.
- **Shared model:** the review comes from the shared gateway; the UI labels the tier that answered, and falls back to the rule-derived review when the reply is unusable.
