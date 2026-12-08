# video-pipeline-search-lab

![eight videos through a fault-prone pipeline, two recovery strategies side by side](docs/screenshot.png)

A video library is processed in five stages (transcode, frame extraction, speech recognition, embedding, indexing) on a small worker pool with two spot GPUs. Two spot GPUs get reclaimed mid-job, one upload is corrupt, and one worker loses its acknowledgement after writing to the index. The same faults run against two recovery strategies, side by side. Then the finished library is searched five ways, and a model answers questions by citing the video segments it used.

**Live:** https://video-pipeline-search-lab.demo.tanglement.ai (simulated cluster, synthetic videos and two fictional tenants).

## Try this (about 3 minutes)

1. Press **Run both recovery strategies**. With per-stage checkpoints and idempotency keys, 3.6% of compute is wasted, nothing is indexed twice, and the corrupt upload goes to a dead-letter queue after three tries. Retrying the whole asset wastes 17.3% of compute, indexes 18 segments twice, and costs more per processed minute ($0.429 against $0.373).
2. In **Ask the library**, press the first sample question and **Ask**. Retrieved segments go to the shared model; the answer must cite one of them. The page says which model answered: a small CPU fallback model, or the offline extractive text if the gateway is busy.
3. Press the last sample. It asks tenant `clinic` about a warehouse video. The system refuses before it calls any model.
4. Read the retrieval table at the bottom: BM25, vector, fusion, re-ranking and hierarchical retrieval on 24 hand-labelled questions, most of them paraphrases.

## Why it is built this way

Video infrastructure fails in the middle of long, expensive stages, so the recovery unit matters. Checkpointing each stage means a reclaimed GPU costs one stage rather than the whole asset, and an idempotency key on the index write turns a lost acknowledgement into a no-op instead of duplicate search results. A poison asset has to stop retrying and be parked where a person can see it. Cost per processed video minute is the number to watch, so the page reports it for each strategy.

On the search side, the lesson of the table is that no single ranker wins: vector search helps paraphrases, BM25 helps exact terms, fusion beats both, and a re-ranker that looks at the surrounding scene and title adds more. Hierarchical retrieval (pick scenes, then segments) scores below flat re-ranking here, and the table shows it plainly. A likely reason is that with only 32 segments there is little to prune and a wrong scene pick loses the answer; the step should pay off on large collections, which this demo does not test.

The model only phrases the answer. Code decides whether to answer (it abstains on weak evidence, per tenant), supplies the evidence, and rejects any citation that was not in the retrieved set or whose segment shares too few words with the answer.

## Run locally

```bash
cd projects/video-pipeline-search-lab
go test -race ./...
go run ./cmd/vidlab eval          # exits 1 if retrieval, recovery or abstention regress
PORT=8080 LLM_GATEWAY_URL=... go run ./cmd/vidlab
```

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

## Technical details

- **Stack:** Go 1.22, standard library only, one static binary (distroless image, 128 MB limit, about 8 MB used), embedded single-page UI. No database; the library and indexes are built in memory at start.
- **Pipeline (`internal/pipeline`):** deterministic simulation on a virtual clock, one tick per minute of cluster time. Stage durations are fractions of video length; CPU stages run on 4 slots at $0.04 per tick, GPU stages on 2 spot slots at $0.25 per tick, with a FIFO queue in front of each pool (the GPU queue peaks at 5). Preemptions fire at ticks 14 and 40 against whichever GPU job is running. `checkpoint` retries only the failed stage, re-runs a lost-ack index write under an idempotency key (18 writes absorbed) and dead-letters an asset after 3 failed attempts of one stage. `whole-asset` restarts from transcode and counts every completed stage as wasted.
- **Search (`internal/search`):** tenant-scoped index over segments (transcript plus a frame caption) and scenes. BM25 (k1 1.2, b 0.75); vector similarity over hashed character trigrams (256 dimensions); reciprocal rank fusion (k 60); a re-ranker over the top 10 that adds exact and stem coverage of the question, coverage in the scene summary and title, and adjacent-term pairs; hierarchical mode picks the top 2 scenes first. Numbers are produced by `go run ./cmd/vidlab eval`: MRR 0.611 (BM25), 0.654 (vector), 0.695 (hybrid), 0.757 (hybrid + re-rank), 0.681 (hierarchical); recall@3 0.625, 0.792, 0.792, 0.833, 0.750.
- **Honest limits of the eval:** 24 questions written by hand, independent of the ranker code (the first draft was too easy, BM25 scored a perfect 1.0, so most were rewritten as paraphrases), over a 32-segment synthetic library; embeddings are hash-based, not learned. It shows how the stages compare, not how any of them performs on real video.
- **Answers (`internal/answer`):** evidence is the top 3 segments of `hybrid+rerank`. Abstain when the best segment shares under 34% of the question terms and its trigram similarity is under 0.30 (measured: 2 of 24 answerable questions wrongly refused, 6 of 8 unanswerable ones refused). The prompt asks for one sentence and a segment id in brackets, limited to 60 tokens; an answer with no citation, one outside the retrieved set, or one that shares under half its content words with the cited segment is replaced by the top segment's text and labelled `extractive fallback`. A 429 from the gateway is also labelled. The support check is lexical: it caught a small model citing the wrong segment for the gum question, but it cannot catch a fluent answer that misstates a segment it quotes, which is why the evidence is shown under every answer. The guided requests are fixed, so the gateway serves them from its cache after the deploy pre-warm.
- **API:** `GET /health`, `GET /api/info`, `GET /api/pipeline`, `GET /api/search?tenant=&mode=&q=`, `POST /api/ask`, `GET /api/eval`, `GET /metrics` (Prometheus text: wasted cost, cost per video minute, makespan, dead-lettered, MRR by mode). At most 3 questions are answered at once.
- **Not claimed:** no real video decoding, no vector database, no workflow engine and no cloud account is touched. The failure behaviour, retry and idempotency logic, retrieval stages and cost accounting are real code covered by tests.
