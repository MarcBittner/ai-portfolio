# flight-deck-document-assistant

A pilot asks a question and gets the passage from the handbook, with the document, revision and page it came from. If the documents do not say, it says so instead of guessing. A model may rephrase the answer, but code checks it, and a daily token budget stops model calls before spend runs away. The aircraft (a "KT-70" turboprop) and every document are made up. **Not for flight use.**

**Live:** https://flight-deck-document-assistant.demo.tanglement.ai

## Try this (about 3 minutes)

1. **Ask** is open. Press **What do I do if hydraulic pressure is low?** The whole checklist comes back as written, its caution sits above the steps, and the source is cited by document, revision, page and section.
2. Press **What does alert ENG-47 mean and what should I do?** The trace shows a lookup tool reading the crew alert table, then following its reference to the checklist.
3. Press **Can we dispatch with one generator inoperative?** The answer is the equipment list row, with its conditions intact.
4. Press **What is the passenger baggage allowance?** It refuses: no loaded document covers it.
5. Switch **Chunking** to *fixed windows* and ask the hydraulic question again to see what careless ingestion does to a checklist.
6. Open **Eval gate** and press **Run eval**: four retrieval setups side by side, with a pass/fail gate.
7. Open **Token budget** and press **Replay 5 crew questions** a few times. At 80% a warning appears; at 100% model calls are blocked. Go back to **Ask**, tick **phrase the answer with the model** and ask: the cited passage still comes back, and the page says the model was not called. **Reset the day** clears it.

## Why it is built this way

An answer in a cockpit gets acted on, so the steps, the number and the caution must be exactly what the document says, and the crew must be able to open the page it came from. The model is optional and only rephrases text that was already retrieved: it must cite those sources and may not state a number they do not contain. The budget is checked before each call, for the worst case, so a burst of requests cannot overshoot it. Running out of budget costs the nicer phrasing, never the answer.

## Run locally

```bash
cd projects/flight-deck-document-assistant
pip install -e ".[dev]"
uvicorn flightdocs.api:app --port 8080   # set LLM_GATEWAY_URL to enable the model option
pytest -q
python -m flightdocs.evals                # exits 1 below the gate
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. One container, 256 MB, `GET /health`, `$PORT`.
- **Ingest (`chunk.py`):** one chunk per checklist or text section with its WARNING and CAUTION lines extracted, one chunk per table row prefixed with the table caption; compared against fixed 260-character windows.
- **Retrieval (`search.py`):** BM25 and hashed word/trigram embeddings fused by reciprocal rank, then a rerank on question-word coverage, exact alert and equipment codes, and the checklist an alert row points to. The embedding is a stand-in that needs no model download.
- **Tools and guardrails (`agent.py`):** `crew_alert` and `equipment_list` lookups when the question names a code; refusal when at most 60% of the question's content words appear in the retrieved text; model replies without valid citations, or with numbers not in the sources, are discarded.
- **Token budget (`budget.py`):** per UTC day, default 6000 tokens (`TOKEN_BUDGET`), estimated at four characters per token. Warn at 80%, block at 100%. Shown at a reference price of $3 / $15 per million input / output tokens; the demo's models are free. The replay button charges estimates without calling a model.
- **Model step (`llm.py`):** an OpenAI-compatible gateway with a labelled fallback tier; busy replies are retried with backoff.
- **Eval gate (`evals.py`, `golden.py`):** 28 hand-written questions, 4 of them unanswerable. Gate: hit@3 ≥ 0.9, MRR ≥ 0.8, answer ≥ 0.85, every unanswerable refused, no false refusal. The set is small, written alongside the documents, and the reranker was tuned against it, so the scores compare setups and catch regressions; they do not estimate real accuracy.
- **Limits:** one in-memory budget shared by all visitors, reset on restart; four short made-up documents; no streaming.
