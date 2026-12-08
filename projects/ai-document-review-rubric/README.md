# AI document review rubric

A reviewer for AI-written engineering documents (design docs, API specs, migration plans, runbooks). It reads a document, applies a rubric for accuracy, completeness and clarity, and returns findings that point at a line and say how to fix it. It then scores itself against human reviewers, so you can see whether a change to the reviewer made it better or worse.

**Live:** https://ai-document-review-rubric.demo.tanglement.ai (synthetic documents, nothing real).

![The eval page](docs/screenshot.png)

## Try it in three minutes

1. **Review a document.** The page opens on a migration plan that says "three phases" but lists four. The findings are on the right, the human label next to them. Click *Write feedback* to have a model phrase the result.
2. **Run eval.** Scores per document type, with the confusion counts, latency and token cost.
3. **Failure clusters.** The documents the reviewer got wrong, grouped by defect type. *Add as test case* writes a new labelled document into the database.
4. **Gate.** Switch the reviewer (top right) to `rubric-v3-fast`. The gate blocks it and names the two document types that lost defect recall.

You can also paste your own document under *Try your own*.

## Why it is built this way

- **Code finds the problems, the model writes them up.** Counts that do not add up, a rollback section that is missing, an endpoint listed twice with different status codes: these are checked by plain code, the same answer every time. The model only phrases the feedback, and its answer is thrown away if it cites a finding that does not exist.
- **The page says who answered.** If the free model, the small CPU model or the offline text answered, the page shows which. When the model answer is rejected, the templated text is shown with the reason.
- **The reviewer is measured.** 60 synthetic documents carry human labels. The eval reports defect recall and precision per document type and agreement with the human verdict (Cohen's kappa).
- **The gate is honest about its own baseline.** `rubric-v1` is the baseline and itself falls below the agreement bar, which is why `rubric-v2` exists. Some false claims are deliberately not in the lexicon; they show up as missed defects.

## Run it

```bash
cd projects/ai-document-review-rubric
pip install -e ".[dev]"
PYTHONPATH=src uvicorn docreview.api:app --port 8080     # UI at http://127.0.0.1:8080
docreview eval --candidate rubric-v2                      # exits 0: gate passes
docreview eval --candidate rubric-v3-fast                 # exits 1: gate blocks, slices named
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the model-written feedback; without it the templated feedback is used.

## Technical details

- **Stack:** Python 3.11, FastAPI, stdlib sqlite3, one static HTML page. No model in the scoring path.
- **Corpus:** `src/docreview/data.py` renders 60 documents (15 per type) from templates with seeded defects; the labels are the injected defect types. `cases.json` is the frozen output and a test checks it equals the generator.
- **Checks** (`checks.py`): count and duration consistency, dangling references, endpoint list versus endpoint sections, status-code sanity, repeated p99 figures, required sections, vague-phrase density, run-on sentences, and a lexicon of known false claims.
- **Reviewers** (`candidates.py`): `rubric-v1` baseline; `rubric-v2` adds the lexicon and a looser vagueness threshold; `rubric-v3-fast` turns off cross-reference and completeness checks on plans and runbooks (the planted regression).
- **Metrics** (`evaluate.py`): per document type verdict accuracy, defect recall and precision (by defect type), kappa, confusion counts; timings are kept out of the compared report. `reports.json` holds the frozen result for each reviewer; tests require an exact match.
- **Gate** (`gate.py`): a slice may not lose more than 0.05 recall against the baseline; kappa against human verdicts must be at least 0.60.
- **Registry** (`store.py`): SQLite at `DB_PATH` (default `/tmp/docreview.db`) keeps run history and test cases added from clusters; the container root is read-only and the database is rebuilt on start.
- **Feedback** (`llm.py`): OpenAI-style call to the shared gateway, `x-visitor-id` forwarded, 90 output tokens. The answer must cite `[F<n>]` ids that exist in the findings.
- **Limits:** the documents are synthetic and short; the rubric is rule-based, so a false claim outside the lexicon is missed by design.
- **Deploy:** `Dockerfile` (non-root, `$PORT`, `GET /health`), `oracle.conf` 256 MB / 0.5 CPU.
