# maintenance-manual-qa-engine

Ask a question about a machine, get the answer from the manual with the page it came from. If the manuals do not say, it says so instead of guessing. The manuals here are made up (a hydraulic power unit, a gearbox and a safety bulletin), but they have the awkward parts of real ones: numbered procedures with warnings, fault-code tables, torque tables and part numbers.

**Live:** https://maintenance-manual-qa-engine.demo.tanglement.ai

## Try this (about 3 minutes)

1. **Ask** is open. Press **How do I replace the return-line filter?** The whole procedure comes back as written, the source is cited by manual, page and section, and the section's safety warning is shown above the steps.
2. Press **What does fault E-417 mean and what should I do?** The trace shows a lookup tool reading the fault-code table row, not a text search.
3. Press **Fault E-504: what do I check?** The fault row names relief valve RV-77 and points to the shaft-seal procedure; the trace shows the system following that reference and returning both passages.
4. Press **What is the warranty period?** It refuses and says why: the question's words are not in the retrieved text. The closest passages are listed for a person to check.
5. Switch **Chunking** to *fixed windows* and ask the filter question again. The procedure is cut in two, the warning is gone from the answer and the wrong passage ranks first.
6. Open **How it reads the manuals** to see the same pages cut both ways, then **Eval** and press **Run eval**: four setups side by side with a pass/fail gate.
7. Tick **phrase the answer with the model** and ask again. The shared free model rewrites the answer; the page names which model answered. Its numbers and citations are checked by code, and if they do not match the sources the plain passage is used and the page says the model answer was rejected. The model runs on a small CPU model, so a question nobody has asked before can take up to a minute; the guided questions are already cached.

## Why it is built this way

Maintenance answers get acted on with a wrench, so the passage, the number and the warning must be exactly what the manual says. Reading the layout carries most of the quality: a procedure stays in one piece, a table row becomes a record that keeps its caption, and part numbers and fault codes are matched exactly (they do not embed well). The model is optional and only phrases text that was already retrieved; the numbers it states are checked against the sources, and warnings are attached by code, never by the model. The eval measures retrieval and answer separately so a drop can be traced to a stage.

## Run locally

```bash
cd projects/maintenance-manual-qa-engine
pip install -e ".[dev]"
uvicorn mmqa.api:app --port 8080     # set LLM_GATEWAY_URL to enable the model option
pytest -q
python -m mmqa.evals                  # exits 1 below the gate
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database, no model download. One container, 256 MB, `GET /health`, `$PORT`.
- **Ingest (`chunk.py`):** layout-aware chunker (one chunk per procedure or text section with its WARNING lines extracted; one chunk per table row prefixed with the table caption) versus fixed 260-character windows over each manual's flattened text.
- **Retrieval (`search.py`):** BM25 over normalised tokens (`e417`, `E 417` and `E-417` are one token; small synonym and stem rules; manual title indexed with each chunk), hashed word/bigram/trigram embeddings with cosine, reciprocal-rank fusion, and a rerank boost for exact part-number/fault-code matches and title overlap. The embedding is a stand-in that needs no model; the point is the wiring and the eval, and it can be swapped for a real embedder behind `Index.cosine`.
- **Agent (`agent.py`):** code routes to `fault_code` and `torque_spec` lookups when the question names a code or part (layout ingest only, since fixed windows have no records), follows "(section x.y)" references, then falls back to search. Refusal rule: if at most 60% of the question's content words appear in the top three retrieved chunks, no answer is given.
- **Model step:** `llm.py` calls the shared gateway (`LLM_GATEWAY_URL`), max 160 tokens, temperature 0. The reply must cite `[S#]` sources that were retrieved and every number must occur in the sources; otherwise the extractive passage is returned. `x_tier`/`x_label` are shown in the page; an offline-tier gateway reply is treated as unavailable.
- **Eval (`golden.py`, `evals.py`):** 28 hand-written questions (24 answerable with required fact strings, 4 not in the manuals). Metrics per setup: hit@1, hit@3, MRR (required facts all present in the top-k text), answer fact match, refusal recall, false refusal. Gate on layout + hybrid + rerank: hit@3 ≥ 0.9, MRR ≥ 0.8, answer ≥ 0.85, every unanswerable refused, no false refusal. On this small corpus keyword-only retrieval over the layout chunks scores about as well as hybrid; the hybrid setup is kept because it handles wording that does not appear in the manual, and the table shows both. The set is small and written by the same author as the manuals, so the numbers show the difference between the setups, not production accuracy.
- **Tests (`tests/`):** chunk boundaries, id normalisation, tool routing and reference following, refusal, citation/number validator, model-answer accept and reject, API, the eval gate and a regression-detection check.
