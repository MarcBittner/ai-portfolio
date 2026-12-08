# rag-lab

A RAG experiment bench that **measures** retrieval quality instead of asserting it.
It ships a synthetic corpus with labelled queries, a grid of pipeline choices, and a
leaderboard — offline, deterministic, no model and no paid account required.

## What it proves

- Retrieval choices are testable: every config is scored against 42 labelled queries.
- Cheap baselines are strong: on this corpus BM25 beats a hashed dense retriever by a
  wide margin, and a lexical rerank closes most of that gap.
- Honest offline limits: without a model there is **no faithfulness score** (an
  extractive answerer is faithful by construction, so scoring it would measure nothing).
  Faithfulness and correctness appear only when an LLM judge is available.

## Run it

```
./run.sh setup && ./run.sh demo && ./run.sh test
./run.sh serve        # http://127.0.0.1:8016
./run.sh smoke        # live HTTP smoke/regression suite (or --url <deploy>)
```

## Corpus and queries

`src/ragbench/data/corpus.txt`: 60 short fictional documents in 12 topic clusters of
five (ferry, battery works, library, ...). Clusters share vocabulary on purpose, so a
chunk that matches "refund" or "fee" is often from the wrong cluster. `queries.txt`: 42
queries with gold doc ids and a gold answer sentence; two have two gold docs. All
content is authored for this repo (CONV-3). Queries are paraphrased, so exact-phrase
matching alone does not win.

## Pipeline axes

| axis | values |
|---|---|
| chunker | `fixed` (words + overlap), `sentence` (sentences packed to size), `recursive` (paragraph, sentence, clause, word) |
| chunk size / overlap | 8..200 words / 0..size-1 |
| embedder | `hash` (hashed unigrams+bigrams, 256-d), `hashchar` (char trigrams), `ollama` (`nomic-embed-text`), `openrouter` (embeddings) |
| retrieval | `dense` (cosine), `bm25`, `hybrid` (reciprocal rank fusion, k=60) |
| reranker | `none`, `lexical` (term coverage + bigram overlap), `llm` (0-10 relevance via the router; falls back to `lexical`) |

A real embedder that is unreachable falls back to `hash`; the result reports
`embedder_used` / `reranker_used` so a fallback is never silent.

## How metrics are computed

Chunk hits are collapsed to a document ranking (first occurrence wins).
With binary relevance over gold docs:

- **hit@k**: 1 if any gold doc is in the top k docs. Reported for 1, `k` (default 3), 5.
- **MRR**: mean of 1/rank of the first gold doc.
- **nDCG@10**: `sum(1/log2(i+1))` over gold docs in the top 10, divided by the ideal
  ordering. Hand-computed toy case in `tests/test_metrics.py`.
- **context precision**: share of the top-`k` chunks (the context given to the reader)
  that belong to a gold doc. With one gold doc and `k=3` the ceiling is about 1/3 when
  a doc is a single chunk, so compare configs rather than reading it as an absolute.
- **answer F1**: token-F1 of the extractive answer (best-overlap sentence in the
  context) against the gold answer.
- **faithfulness / correctness**: LLM judge, only when a model is reachable, on the
  first 8 queries per config (cost cap). Reported as `null` offline.
- **latency / cost**: wall-clock index and per-query time; estimated context tokens.
  `est_usd` is `0` offline and when the judge is a local model.

## Offline sweep results

Default grid (24 configs: chunker fixed/recursive x size 16/32 x dense/bm25/hybrid x
rerank none/lexical, hash embedder, seed 0), sorted by MRR. Regenerate with
`python -m ragbench.prebake` (a test fails if this file drifts from the code).

| # | config | hit@1 | hit@3 | MRR | nDCG@10 | ctx prec | ans F1 |
|---|---|---|---|---|---|---|---|
| 1 | `fixed-32/0 \| hash \| bm25 \| none` | 0.952 | 0.976 | 0.969 | 0.967 | 0.341 | 0.451 |
| 2 | `recursive-32/0 \| hash \| bm25 \| none` | 0.952 | 0.976 | 0.965 | 0.964 | 0.365 | 0.481 |
| 3 | `fixed-32/0 \| hash \| bm25 \| lexical` | 0.929 | 0.976 | 0.957 | 0.959 | 0.341 | 0.451 |
| ... | | | | | | | |
| 21 | `recursive-32/0 \| hash \| dense \| none` | 0.571 | 0.762 | 0.690 | 0.736 | 0.254 | 0.432 |
| 24 | `fixed-16/0 \| hash \| dense \| none` | 0.500 | 0.738 | 0.643 | 0.703 | 0.254 | 0.381 |

Finding 1, retrieval method (recursive-32): dense MRR 0.690, hybrid 0.851, BM25 0.965.
Hashed embeddings carry no semantics beyond shared tokens, so fusing them with BM25
dilutes BM25.

Finding 2, reranking (recursive-32, dense): lexical rerank lifts MRR 0.690 to 0.904 and
hit@1 0.571 to 0.881. The reranker re-scores the same top-10 on lexical evidence, so
this says dense retrieval was missing lexical matches, not that reranking is magic.

Caveat: the corpus is small and lexically easy. Trust the ordering of configs, not the
absolute scores, and rerun with a real embedder (`embedders: ["ollama"]`) to see the
dense gap change.

## API

`GET /health`, `/providers`, `/corpus`, `/findings`, `/default-grid` ·
`POST /run` (one config, per-query detail) · `POST /sweep` (grid, capped at 24, returns a
leaderboard) · `POST /query` (retrieved chunks with scores for one query).

## Providers

Same router as the rest of the portfolio: local Ollama, then paid, then free OpenRouter,
then the deterministic offline path. See `GET /providers` and the Engine Diagnostics
panel. Keys are read from the environment only and never returned.
