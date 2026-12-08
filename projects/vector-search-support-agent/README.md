# vector-search-support-agent

A customer says their search is slow, or returns too little, or ranks the wrong things. This agent reproduces the problem on a synthetic index, names the cause from measurements, builds the fix and a docs example, and only calls the fix ready after a validator has run it.

**Live:** https://vector-search-support-agent.demo.tanglement.ai (synthetic customers, no sign-in)

![The support channel after a diagnosis](docs/screenshot.png)

## Try this (about three minutes)

1. Open the page. The first channel is a healthy integration. Press **Reproduce and diagnose**: five probes, a verdict of "No fault found", every validator check green, and a docs example that is safe to send.
2. Pick the second channel, a customer whose per-tenant search returns 3 results instead of 10. Press the same button. The probes show the filter running after the nearest-neighbour search; running it inside the search returns the full 10. The fix is checked against an exact scan: rows, recall, the filter, and warm and cold latency.
3. Press **Try the obvious fix instead**. It raises one setting and leaves the cause alone, and the validator rejects it: the badge turns to "not ready" and the docs example is withheld.
4. Read the **Risks** (each one names the input it came from), the **Plan** (owners and status) and the **Draft reply**. The page shows the model's first read of the customer's message next to the measured verdict, and says which model wrote the reply.
5. Open the other three channels: wrong ranking (Euclidean distance on vectors that are not unit length), full-text search that misses an article (a tokenizer that keeps case, punctuation and plurals), and a query that takes 750 ms (it pulls 400 rows with every attribute to show 10).
6. Use **Run a query against this customer's index** to edit a query yourself.
7. Open **Eval** for diagnosis accuracy over 30 generated customers.

## What it shows

- **Reproduce first.** The customer's query is run exactly as sent; the report is a measurement before it is a theory.
- **Code decides, the model narrates.** Causes, fixes and verdicts come from tested code over the probes. The model, through the shared gateway, guesses a cause from the customer's message and drafts the reply; code rejects a draft that cites missing evidence or states a number that is not in the facts. When a small fallback model answered, or none did, the page says so.
- **Nothing is ready without a pass.** The fix is run against the same index and checked; an unverified fix has no docs example.
- **Honest limits.** The index and the customers are synthetic, and latencies come from a declared cost model, not a stopwatch.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8047
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to use a model; without it everything still works with deterministic text.

## Technical details

- Python 3.11, FastAPI, one static page, state in memory and rebuilt on start. Container: non-root, `$PORT`, `GET /health`, 256 MB.
- `engine.py`: stdlib search engine. Hashed bag-of-words embeddings (24 dimensions), k-means clustering into 12 cells, a probe-the-nearest-cells search (`nprobe`) with `pre` or `post` filtering, an exact scan, BM25 over a configurable tokenizer (lowercase, split, stem), and the latency model: 8 ms round trip, 2 ms per cell warm and 30 ms cold, 0.12 ms per row, 0.5 ms per KB returned.
- `customers.py`: five synthetic customers (one healthy, four with one injected fault each). The fault label exists only for the eval; a test confirms the diagnoser never reads it.
- `diagnose.py`: probes (as sent; filter inside the search; exact scan with the configured metric against cosine; lean query; index statistics), then ordered rules. Fewer rows than wanted that a pre-filter restores is post-filter starvation. Under 0.5 overlap with the cosine ranking and a vector-norm spread of at least 3x is a metric mismatch. A missing named article that a normalising tokenizer returns is a tokenizer fault. Latency over budget that a lean query removes is over-fetching. Anything else is escalated as unclear.
- Fixes are built per cause and run through `validate`: enough rows, every row respects the filter, recall of at least 0.8 against the exact cosine ranking (vector) or the named articles present (full-text), warm latency at most 100 ms and cold at most 300 ms.
- `narrate.py`: triage label and reply through `llm.py`; a draft is kept only if every cited `[eN]` exists and every number appears in the facts. Otherwise the deterministic reply is shown, labelled.
- `evaluate.py`: 5 customer kinds x 6 corpus seeds, scoring cause, verified fix, ready-only-if-validated, and rejection of a naive fix per kind; gate 0.95. Tests break the diagnoser on purpose to show the eval can fail. One seed of the metric case is diagnosed as unclear: the overlap probe sits above its threshold there, and the report lists it. The corpora are generated, so this measures the agent on invented cases, not on real traffic.
