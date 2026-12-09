# search-change-gate

A review desk for changes to a search ranker. A change goes in as a small config patch. Out come relevance scores for each kind of query, the projected hosting cost, and a **SHIP** or **BLOCK** decided by code. A model drafts the review and proposes fixes, and code checks both before you rely on them.

**Live:** https://search-change-gate.demo.tanglement.ai (synthetic parts catalog; no real customer content).

## Try this (about 3 minutes)

1. **A good change ships.** Shopper words are mapped to catalog words. One query class improves and none gets worse.
2. **An agent says "ready to merge".** Average relevance really is up, yet part-number lookups broke, so the change is blocked. Click a query id to see the results before and after.
3. **Ask for the AI review.** The draft must cite queries that actually regressed and may not state a number that was not measured. A draft that fails is shown as thrown away.
4. **Let AI propose a fix.** The patch is measured by the same gate. If the model's patch fails, a rule-based fix is shown next to it.
5. **The agent loosens the gate.** The patch also raises the pass threshold. A change cannot rewrite its own gate.
6. **Better relevance, over budget.** Larger embeddings help slightly and would cost several times as much to host.
7. **Can the gate be trusted?** A set of changes built to be harmless or harmful, scored by this gate and by an "average did not fall" gate.

The patch box is editable, so you can write your own change.

## Why it is built this way

- **An average hides damage.** The gate checks every query class separately, so a large gain in one cannot pay for a loss in another.
- **Code decides; the model assists.** No model takes part in the verdict.
- **Agent-written changes need a fence.** Labels and thresholds are outside what a change may edit.
- **Cost is part of the review.** Vector size is a capacity decision, so it sits next to relevance.

## Run locally

```bash
cd projects/search-change-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn searchgate.api:app --port 8080     # http://127.0.0.1:8080
PYTHONPATH=src python -m searchgate.evaluate              # gate self-test, exits 1 on a miss
pytest -q && ruff check src tests
```

Set `LLM_GATEWAY_URL` to use the model switch. Without it the page runs on offline rules.

## Technical details

- Python 3.11, FastAPI, numpy. Static page, in-memory data, no database. One container; `GET /health`; serves on `$PORT`.
- `data.py`: 160 seeded synthetic products and 36 queries in four classes (part number, head, shopper words, misspelled). Relevance grades follow from how each product and query was generated, not from any ranker.
- `rank.py`: BM25 over part number, title and description, blended with latent semantic (LSA) vectors trained on the catalog over words and character trigrams. It is a small stand-in for an embedding model, so absolute scores say nothing about one.
- `gate.py`: nDCG@10 and MRR per class. A class may drop by at most 0.02 on either. Cost is vector bytes for 20 million documents and 3 replicas on an illustrative price card, with a monthly budget. Because the sample is tiny, changing the embedding size barely moves relevance here; the cost side is the point of that step.
- The Solr `edismax` parameters and Vespa rank profile on the page describe the change in those terms. They are not run against either engine.
- `agent.py`: the review is rejected if it cites a query that is not in the evidence, states an unmeasured number, or recommends shipping a blocked change. Its reasoning in words is not checked. A proposed patch is range-checked, then measured.
- `evaluate.py`: the self-test shows the gate behaves as designed on constructed changes. It is not evidence about real traffic.
- The model is reached through a shared free gateway. The page names the model that answered, or says that offline rules did.
