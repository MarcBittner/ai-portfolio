# bom-carbon-footprint-agent

Turns a messy electronics bill of materials into a product carbon footprint, and shows you when the AI is wrong.

Buyers of electronics are asked for the carbon footprint of what they build. The inputs are free-text purchasing lines ("CAP 10uF 25V", "aluminium case") with masses missing for some parts. This demo does the work in three layers:

- **Mapping.** Each line is matched to an emission factor by rules, with a confidence. Weak or tied matches are flagged for a human. A free model (through a shared gateway) is asked only about the flagged lines, and only allowed to pick from the options the rules offered.
- **Arithmetic.** Quantity x mass x factor is plain code. The model never produces a number that is displayed as a result.
- **Chasing missing data.** An agent asks suppliers for missing masses, rejects a value that is physically implausible, and marks a non-answer as a visible estimate instead of a guess.

Everything the model writes is checked afterwards: numbers against the computed ones, line ids against the real lines. Wrong numbers are replaced by the code value and shown; invented ids are dropped and shown.

## Try it (about three minutes)

Open the live page. It loads a 14-line sample BOM. Press the buttons in the "Try this" strip:

1. **Analyze the sample BOM.** Lines, mapped factor, confidence, kg CO2e per line and in total, and a checked summary.
2. **Chase missing supplier data.** Watch the agent's steps: one value accepted, one rejected as implausible, one supplier that never answers, so that line becomes an estimate.
3. **Inspect the ambiguous line.** "CAP 10uF 25V" could be ceramic or electrolytic. Two candidates tie, so it asks a human. Override it; the change and your reason appear in the audit tab.
4. **Inject a wrong model answer.** A deliberately wrong summary (bad total, invented line id) is caught and corrected on screen.
5. **Ask it to certify the product carbon neutral.** Refused in code before any model call.

Then open the **Eval** tab: accuracy per class on a labelled set and on a held-out set, the number-drift check, and the regression gate. The model selector switches between offline rules and the free model; the page says which tier answered.

## Run it

```bash
pip install -e ".[dev]"
PYTHONPATH=src uvicorn bomcarbon.api:app --port 8080     # set LLM_GATEWAY_URL to use a model
PYTHONPATH=src python -m bomcarbon.evaluate              # offline eval, exits non-zero if the gate fails
pytest
```

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (in memory), one static page. No external services needed; one container, 256 MB, `GET /health`, listens on `$PORT`.
- **Mapper** (`mapper.py`): weighted keyword scores per factor; confidence = half absolute strength, half margin over the runner-up; below 0.60 means "needs review". A line with no keyword hit is unmapped, never defaulted.
- **Model use** (`pipeline.py`, `llm.py`): one OpenAI-compatible call to the shared gateway for flagged lines, one for the summary. The reply must be JSON; any factor id not in that line's option list is dropped and listed. Model-suggested mappings stay "needs review". If the gateway is unreachable or over its visitor limit, rules answer and the page says so. `x_tier` from the gateway is shown as the route label.
- **Verification** (`verify.py`): every `N kg` in the summary must match a code value (total, line, category) within 0.5%; otherwise the nearest code value is substituted and the drift is listed. Cited `Lnn` ids must exist.
- **Agent** (`agent.py`): fixed policy, two attempts per supplier, plausibility range per factor class (`factors.py`); the model only drafts request wording, and a draft that omits the line id is discarded for the template.
- **State** (`store.py`): per-session overrides and chased masses; the audit log is hash-chained and the chain is re-verified on read.
- **Guardrail** (`guard.py`): regex rules for unverifiable environmental claims, requests to hide estimates, and instruction injection; run before any retrieval or model call.
- **Eval** (`evaluate.py`, `eval-report.md`): 52 dev lines written alongside the rules (accuracy 1.00 and therefore not informative on its own) and 16 held-out lines written afterwards and never used to tune them (accuracy 0.5625; all 7 misses are flagged for review, none confident-wrong). Gate: dev accuracy >= 0.95, no confident-wrong held-out line, all drift probes classified. Reproduces to the digit offline.
- **Data:** synthetic lines, synthetic suppliers, illustrative emission factors. Not for reporting.
- **Limits:** one fixed sample BOM, a 24-factor table, keyword rules rather than embeddings. The structure (mapper, verifier, agent, audit) is what carries over to real data.
