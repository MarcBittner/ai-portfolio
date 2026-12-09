# vision-workflow-spec-builder

![Vision workflow spec builder](docs/screenshot.png)

A customer says what they want to inspect and gives a handful of example parts, each with a detector score and a human label. This page turns that into a workflow: load images, run the detector, apply a threshold, send what is above it to a person, keep an audit log. A model proposes the workflow and its numbers; code recomputes the threshold and the review load from the examples. When the examples cannot support a workflow (no defects, unlabelled parts), the right output is a follow-up question, not a guess.

**Live:** https://vision-workflow-spec-builder.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Scratches on bottle caps.** Press "Run it": threshold 58, the lowest score of any defective example, so no defect is missed; 36% of parts go to review. Press "Deploy workflow (simulated)".
2. **Only good parts supplied.** No defective example: the agent asks for one and builds nothing.
3. **Review budget too small.** The same data as the weld case, with a 20% limit: a conflict is raised with the numbers.
4. **Unlabelled examples.** One part is marked unsure: the agent asks for the label.
5. **Just one defective example.** A workflow is built, with a thin-evidence warning.
6. **Bad proposals.** Six wrong answers (threshold too high, build without defects, ignore the budget, build on an unsure label, drop the audit step, hide thin evidence). Each is rejected.

## Why it is built this way

- Going from a problem statement and examples to a reliable workflow means the system must know when the examples are not enough.
- The threshold and review load are arithmetic on the user's own data, so code owns them and the model only drafts.
- Each decision is a record: examples used, rules triggered, model tier, so a reviewer can see why a workflow was or was not built.

## Run it locally

```bash
cd projects/vision-workflow-spec-builder
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): R1 no defect example, R2 a label other than ok or defect, R3 review load above the budget, W1 fewer than three defect examples. R1 or R2 gives ask_for_examples; R3 gives flag_conflict; otherwise build_workflow.
- **Threshold:** the lowest score among defect examples. **Review load:** round(100 x parts at or above it / all parts).
- **Workflow:** a fixed five-step pipeline (ingest, detect, threshold, route to review, audit log); a proposal may not add or drop steps.
- **Data:** six synthetic example sets; no camera or detector is connected.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
