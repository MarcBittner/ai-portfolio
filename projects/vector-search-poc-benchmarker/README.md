# vector-search-poc-benchmarker

A pilot benchmarker for vector search. Give it a prospect's sample documents and the notes from a discovery call. It builds 24 index designs (three chunk sizes, four index types, two ways of applying a metadata filter), measures each one against an exact baseline, projects the cost to the prospect's production size, and recommends a design. The recommendation is checked by code before it is called ready.

**Live:** https://vector-search-poc-benchmarker.demo.tanglement.ai (synthetic data; no real customer content).

## Try this (about 3 minutes)

1. Press **1. Support knowledge base: analyze**. The call notes become requirements (recall, latency, monthly budget, filter field). The corpus is profiled, and each risk lists the field or rows it came from.
2. Press **2. Generate the recommendation**. All 24 designs are measured against exact search on labelled queries. The table and chart show recall, hit rate, scan share, cost per 1,000 queries and cost per month. The chosen design is validated by replaying it on the recorded queries, then a POC script is generated. Compare it with the exact-search baseline row.
3. Press **3. Retail catalog: why is it not ready?** This prospect's region field was merged from three systems and has several spellings of one value. Filtered searches silently lose half their answers. The page names the cause, the evidence rows and the fix, and marks the plan NOT READY.
4. Press **4. Apply the fix and re-run**. Before and after: hit rate, vector count, status, chosen design.
5. Press **5. Show the eval**: diagnosis per defect class over 12 corpora, plus the gates.

Tick the box to let the shared free model read the call notes and choose between designs that already meet every target. The page says which model answered. If the model's answer cannot be verified, the page says so and uses the rule choice.

## Why it is built this way

- **Code measures; the model proposes.** Recall, latency, cost and the READY verdict come from tested code. The model may extract the requirements and pick among designs that already pass; any number in its reply must exist in the measured row, and any pick outside the feasible set is thrown away. Its wording is not checked, and the page says so.
- **Recall is against exact search.** The baseline is a full-precision scan of the same chunks with the same filter, so recall measures the index and not the embedding.
- **The cost is a projection and says so.** The price card is illustrative, not a vendor price list. Change `PRICE` in `bench.py` and everything recomputes.
- **A defect blocks the plan.** Spelling drift in a filter field, vectors of the wrong dimension and copied documents each stop the plan from being marked ready, with the evidence.

## Run locally

```bash
cd projects/vector-search-poc-benchmarker
pip install -e ".[dev]"
PYTHONPATH=src uvicorn vsbench.api:app --port 8080     # http://127.0.0.1:8080
pytest -q && ruff check src tests
```

Set `LLM_GATEWAY_URL` to use the model switch. Without it the page runs on offline rules.

## Technical details

- Python 3.11, FastAPI, numpy. Static page, in-memory data, no database. One container; `GET /health`; serves on `$PORT`.
- `corpus.py`: three seeded synthetic prospects (support articles filtered by product, contract clauses by jurisdiction, a retail catalog by region) with labelled queries. Each query asks for one fact in one document. `inject` adds a known defect; the retail sample ships with spelling drift.
- `embed.py`: signed feature hashing of unigrams and bigrams into 256 dimensions, idf-weighted. Deterministic, so every number reproduces. It is not a semantic model, so absolute hit rates say nothing about a real embedding model; the comparison between designs on the same vectors is what is measured.
- `index.py`: `flat` (exact), `sq8` (int8 scalar quantisation), `ivf25` and `ivf50` (k-means lists, probing 25% or 50% of them). Filters apply before scoring (pre) or after fetching three times k (post).
- `bench.py`: ANN recall at 10 against exact search, hit@5 on the gold document, median and p95 search latency over three repeats, share of vectors scanned, and projected cost. Cost per query is scanned share x production vectors x 1024 dimensions x bytes per dimension x price per GB; storage is priced per GB-month. Latency is measured on the sample, a few hundred to a few thousand vectors, so it does not predict production latency.
- `health.py`: profile, blocking-defect diagnosis (spelling drift via normalised comparison against the declared values, dimension mismatch, exact-copy share of 15% or more), fixes, and risks with sources.
- `agent.py`: requirement extraction (regex, or the model with every number checked against the regex result), feasible-set selection (recall, p95, budget, hit rate within 0.05 of the best and at least 0.8), model pick with number-support validation, replay validator, POC script that must parse.
- `evaluate.py`: 3 prospects x 4 conditions (clean plus three injected defects). Gates: no defective corpus is ready, every clean corpus is ready, diagnosis equals the injected defect with no extras, the metadata fix lifts baseline hit rate by 0.2 or more, the baseline scores recall 1.0 against itself. The defects come from this repo's own generator, so the eval tests the detector and the gate, not how common these defects are in the wild.
- Limits found while building: on these hashed vectors, int8 quantisation keeps recall near 0.98 at a quarter of the scan cost, while cluster probing loses much more recall; that ranking may differ on a real embedding model and at a million vectors, which is why the first risk in the list says to rerun at that size.
- `oracle.conf`: 512 MB, 0.5 CPU. LLM calls go through the shared gateway (`LLM_GATEWAY_URL`); the CPU fallback model answers short prompts in seconds and the page labels it.
