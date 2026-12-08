# litigation-batch-review-pipeline

A model reading ten thousand documents will time out, return broken output, quote text that is not on the page, or confidently call the wrong label. This project is the plumbing that makes a first-pass document review survive that: a batch job that can crash and resume, never does the same work twice, retries and fails over between models, rejects output it cannot verify, and sends the leftovers to a human. It labels a synthetic discovery set (hot, privileged, responsive, not responsive) for a fictional supply-contract dispute.

**Live:** https://litigation-batch-review-pipeline.demo.tanglement.ai · Every document and person is fictional.

## Try this (about 3 minutes)

1. Set provider health to **flaky** and press **1. Run the batch**. 46 documents are reviewed. The counters show retries, failovers, and bad outputs that were rejected. Click a row to see its trace and the verified quote.
2. Press **Reset**, then **2. Crash after 20**, then **3. Resume**. The resumed run skips what was already committed and finishes the rest with the same result as an uninterrupted run.
3. Press **4. Run again**: nothing is processed and no model is called.
4. Two scans with no text land in the dead-letter queue immediately (retrying them would be wasted money). Press **5. Retry dead letters** to see them stay there with the reason.
5. Pick **outage** and run on a fresh job: the primary model is down, every document fails over to the second model (the primary's timeouts cost latency, not tokens), and the latency counters rise.
6. Press **6. Live model, 5 docs**: a real small model answers through the shared gateway. Its replies pass the same checks, and the row says which model tier answered. A small model fails the checks more often, which is the point.
7. Press **7. Eval**: accuracy, hot-document recall and ungrounded quotes accepted, with guardrails on and off, for each provider health level.

## Why it is built this way

- **Idempotency key per document** (id, content hash, prompt version). A committed result is never recomputed, so crash recovery and repeat runs are free.
- **Validate before trust.** A reply must be parseable, use a known label, and quote text that is really in the document. A reply that fails is retried, then sent to the next provider.
- **Failover chain with a floor.** Primary model, cheaper second model, keyword rules. Rules answers are always flagged for human review.
- **A wrong answer that looks right needs another check.** A confidently wrong label passes the validator, so every positive label is confirmed by the cheaper model; on disagreement the more serious label is kept and the document goes to review.
- **Context budget.** Long documents are split into chunks; the most serious label found in any chunk wins.
- **Quality is measured, not assumed.** The eval scores labels against attorney labels per class, and the gate fails if hot-document recall drops or an ungrounded quote is accepted.
- **Known miss kept visible.** A marketing disclaimer containing the words "legal advice" fools the simulated model (a false privilege call). The eval shows it.

## Run locally

```bash
cd projects/litigation-batch-review-pipeline
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8140
./run.sh test && ./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page; state in memory (jobs and caches are per job id, capped at 40). Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB.
- `corpus.py`: seeded generator of 46 documents (hot 10, privileged 12, responsive 12, not responsive 12) with duplicates, three long documents whose key sentence sits in the second chunk, a disclaimer decoy and two empty scans.
- `providers.py`: `model-a` and `model-b` are simulated by a keyword-cue classifier whose output is corrupted by seeded faults (timeout, truncated JSON, label outside the schema, quote not in the source, confidently wrong label); fault rates per provider health level. `live` calls the shared gateway (`LLM_GATEWAY_URL`) with a 60-token JSON answer. `rules` is a smaller keyword set.
- `guardrails.py`: JSON extraction, label enum, quote-in-source check (whitespace and case normalised), confidence range.
- `pipeline.py`: chunking at 600 characters, content-hash cache, 2 attempts per provider, failover, second opinion on positive labels, merge by priority, dead-letter queue, `stop_after` to simulate a crash, `only` to retry dead letters. Latency is simulated per provider (900 ms, 400 ms) except live calls, which are measured; cost is characters/4 times a per-provider price.
- `evaluate.py`: precision and recall per class, accuracy over committed documents, ungrounded quotes accepted, for 3 health levels with guardrails on and off. The faults are seeded, so this tests the pipeline, not a model.
- Tests: `pytest -q` (validator, chunking, idempotency, crash and resume equivalence, cache, dead letters, failover, eval gate, API); lint `ruff check src tests`.
