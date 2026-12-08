# search-api-eval-for-agents

The first thing a solutions engineer builds for a prospect: a bake-off that runs the prospect's own questions across several search backends and says, with numbers, which one an AI agent should use. Then it turns the answer into a trial configuration, checks that configuration before calling it ready, and writes the handoff for the engineer who takes the customer to production.

**Live:** https://search-eval.demo.tanglement.ai (three fictional prospects; the four backends are deterministic simulations, and the page says so).

## Try this (about 3 minutes)

1. Press **1. Scout: which backend wins?** A sales-research agent needs answers from the last 90 days at 2M queries a month. Four backends are scored on ranking quality (nDCG), top-3 recall, freshness, answer facts, latency and monthly cost. The fresh-aware hybrid wins by a wide margin on quality; the page also shows what it costs and which risk that creates. Each risk quotes the call note it came from.
2. Press **2. Devdocs: a close call.** For an API-docs assistant the cheap keyword index nearly ties the semantic one. The page flags a margin that small instead of declaring a winner with false confidence.
3. Press **3. Regwatch: the config is broken.** The customer's own allowlist has a typo in one domain. The generated configuration is **blocked**, never marked ready, no handoff is produced, and the diagnosis names the cause, the questions that failed, and the exact fix, then re-validates it.
4. Press **4. Ask the reference agent.** It answers one of the customer's questions with numbered citations. Tick the optional box to let a free hosted model word the answer: its citations and numbers are checked against the retrieved sources and the answer is thrown out if they do not match. The page names which model answered.
5. Press **5. Show the eval.** Per-backend numbers over all fifteen questions, diagnosis accuracy per injected fault, and the gate.

## Why it is built this way

- **The code decides; the model narrates.** Scores, the pick, readiness and the diagnosis come from tested code. A model may word an answer or the case, but only if every citation points at a retrieved source and every number appears in its cited source or in the benchmark table.
- **The winner must fit the customer's constraints.** A backend that blows the latency or monthly budget, or misses the pilot recall target, cannot be recommended however well it scores.
- **Nothing is ready without a validator pass.** Five checks run against the customer's recorded questions: every question answered, recall target, source age, p95 latency, monthly cost.
- **A close call is reported as a close call.**
- **Works offline.** No key and no network are needed for any number on the page.

## Run locally

```bash
cd projects/search-api-eval-for-agents
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step; in-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB is plenty.
- `data.py`: 36 fictional documents (published dates, hosts), three prospects with discovery notes and five labelled questions each (graded relevant documents, facts the answer must contain, freshness window). Each corpus holds older pages that match the question's words exactly, because that is what breaks naive retrieval.
- `backends.py`: four backends behind `search(backend, query, config)`: BM25 keyword; semantic (BM25 plus a concept lexicon that links paraphrases); hybrid (reciprocal-rank fusion of both, boosted by recency); a title-only, popularity-weighted SERP proxy that returns one-sentence snippets. Filters (`include_domains`, `start_published_date`, `num_results`) mirror what a real search API accepts. A live adapter only has to return the same hit shape. Latency and per-1k cost are declared profiles, not measurements.
- `metrics.py`: nDCG@5 with graded gains, top-3 recall, share of top-5 inside the freshness window, share of required facts in an extractive answer built from the top three hits, p50/p95 latency, monthly cost, weighted composite. The pick is the best composite among backends that clear the customer's constraints.
- `poc.py`: requirements parsed from the discovery notes (volume, budget, p95, window, recall target, allowlist), each remembered with its note id; configuration builder; validator; risk rules that quote the source sentence; handoff markdown.
- `diagnose.py`: counterfactual diagnosis. For a failing recall check it applies each candidate fix alone (typo in an allowlist domain by closest indexed host, allowlist missing the host that serves the answers, date window too narrow, too few results, weak backend) and names the one that clears the failure; if none does, it says "inconclusive".
- `agent.py`: reference agent and case writer. `check_answer` requires at least one citation, every citation inside the retrieved set, and every number present in a cited source. Rejected model text falls back to the extractive answer, and the reason is shown.
- `evaluate.py` (`./run.sh eval`, also `GET /api/eval`): per-backend scores, diagnosis by fault injection (five fault classes over the three prospects; injections that do not break validation are counted as harmless and must be diagnosed healthy), six crafted answers for the grounding check, and the gate. Output is a pure function of the data: the digest is identical across runs. The expected-winner labels were written after the first run, so treat that single gate line as a regression check, not as independent validation.
- LLM calls go through the shared free LLM gateway (`LLM_GATEWAY_URL`); with no gateway, or on any failure, the offline text is used and labelled.
