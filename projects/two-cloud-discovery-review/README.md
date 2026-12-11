# two-cloud-discovery-review

Production AI for legal discovery, run the way an engineering team should run it. A first-pass document review (hot, privileged, responsive, not responsive) calls an Amazon Bedrock model first and fails over to an Azure OpenAI model, then to keyword rules. The batch can crash and resume, never does the same work twice, rejects output it cannot verify, sends the leftovers to a human, and a labelled eval gates every change. It is a variant of [litigation-batch-review-pipeline](../litigation-batch-review-pipeline) framed for a two-cloud enterprise AI team.

**Live:** https://two-cloud-discovery-review.demo.tanglement.ai · Every document and person is fictional. The two cloud models are simulated with seeded faults; step 6 calls a real small model.

## Try this (about 3 minutes)

1. Set provider health to **flaky** and press **1. Run the batch**. 46 documents are reviewed. The counters show retries, failovers, and bad outputs that were rejected. Click a row to see its trace and the verified quote.
2. Press **Reset**, then **2. Crash after 20**, then **3. Resume**. The resumed run skips what was already committed and finishes the rest with the same result as an uninterrupted run.
3. Press **4. Run again**: nothing is processed and no model is called.
4. Two scans with no text land in the dead-letter queue immediately (retrying them would be wasted money). Press **5. Retry dead letters** to see them stay there with the reason.
5. Pick **outage** and run on a fresh job: the primary model is down, every document fails over to the second model (the primary's timeouts cost latency, not tokens), and the latency counters rise.
6. Press **6. Live model, 5 docs**: a real small model answers through the shared gateway. Its replies pass the same checks, and the row says which model tier answered. A small model fails the checks more often, which is the point.
7. Press **7. Eval**: accuracy, hot-document recall and ungrounded quotes accepted, with guardrails on and off, for each provider health level.

## Why this fits a director of rapid development and DevOps enablement

- **Production AI on AWS and Azure, not a prototype.** The same job runs against a Bedrock-style primary and an Azure OpenAI-style secondary. An outage in one cloud costs latency, not results.
- **Engineering practice a rapid-development team can adopt.** Idempotency keys, retries with a floor, a dead-letter queue and crash-resume are small, tested functions a low-code team can call from a flow instead of rebuilding each time.
- **Testing and release gates for AI.** The eval replays the labelled set at three provider health levels with guardrails on and off; a change that drops hot-document recall or accepts an invented quote fails the gate before it ships.
- **Sensitive, regulated data.** Every label must quote text that is really in the document; positive calls get a second opinion; anything uncertain goes to a person.
- **Operable.** Counters for retries, failovers, rejected outputs, cost and latency are the numbers an on-call engineer and a budget owner both need.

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
cd projects/two-cloud-discovery-review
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
