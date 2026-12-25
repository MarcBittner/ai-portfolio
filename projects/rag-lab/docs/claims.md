# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "**Scores come from labelled questions.** Each of the 42 questions names the document or documents that answer it." | src/ragbench/data/queries.txt:1 | pytest corpus shape test
- "**Retrieval scores repeat.** With the built-in embedder and no model reranker, the same seed and setup give the same quality scores." | src/ragbench/embed.py:13 | pytest test_sweep_determinism_with_fixed_seed; live demo and ./run.sh demo gave the same scores
- "**No judge without a model.** The offline run reports word overlap with a reference answer and no faithfulness score." | src/ragbench/bench.py:126 | live demo: ans F1 column, Judge offline
- "**Stored findings are tested.** A test rebuilds the two findings and fails if the saved file differs." | tests/test_pipeline.py:123 | pytest 55 passed, 5 skipped
- "On the default data, BM25 keyword search reaches an MRR of 0.965 against 0.690 for the hashed dense search, with recursive 32-word chunks." | src/ragbench/data/findings.json:1 | live demo finding tables
- "A word-matching rerank lifts the dense result to 0.904." | src/ragbench/data/findings.json:1 | live demo finding tables
- "Through the API, a judge can grade up to 8 questions per setup, and a model reranker can be chosen." | src/ragbench/bench.py:126 | read in code; a stubbed model was called by the llm reranker

## Not run

./run.sh smoke was not run. ./run.sh test was run with closed local ports refusing connections (this machine otherwise leaves them hanging).

## Pictures

Pending: added later by a script.

## Unsure

None.
