# search-noise-cutter

A search agent that cuts the noise. You ask a question; it searches a small invented web, throws away the pages that waste your time, tells you why each one went, and answers with quotes you can check.

The web here is made up: 42 pages on three everyday topics (flying with a power bank, a sourdough starter that smells like nail polish, restarting a heat pump after an outage). Each topic has a few good pages and a lot of the usual junk: ad-driven "Top 10 best..." pages, the same article copied onto other sites, and years-old advice that is now wrong. All names, sites and dates are fictional.

## Try this (about three minutes)

1. Open the page and click **can I fly with a lithium power bank**.
2. Look at the bar at the top: how many pages looked relevant, how many were thrown away and why, how many were kept.
3. Read the answer. Each sentence ends in a number that points at a kept page, and the sentence is a quote from that page.
4. Open **Thrown away**. Each page has a reason: an ad page with its warning signs, a copy that is 80% the same as an earlier page, advice that is four years old while newer pages say otherwise.
5. Open **What plain keyword search returns** at the bottom: the same question without the agent puts ad pages first.
6. Click **how do I renew a passport**. Nothing in the index answers it, so the page says "Not found" instead of guessing.
7. Open the **Eval** tab: plain search against the agent on all three topics, per kind of junk, with a pass/fail gate.
8. Switch the selector to **free language model** and search again. The model rewrites the query and writes the answer; the page says which tier answered. If the model's quotes are not on the pages, they are thrown out and the built-in answer is shown instead.

## Why it is built this way

- Most of the noise in search is predictable: ads, copies and stale pages. Plain rules catch them reliably and can say why, so the code decides what is dropped and the model only helps with phrasing.
- A dropped page you cannot inspect is a bug waiting to happen. Every drop shows its reason on screen, and a page with a listicle-style title ("7 reasons...") is kept when it is a real answer.
- An answer without a source is a guess. Every claim is a quote that code re-reads from the page before it is shown.
- It says "not found" when the index has nothing, rather than stretching to the closest page.

## Run it

```bash
cd projects/search-noise-cutter
pip install -e ".[dev]"
PYTHONPATH=src uvicorn noisecut.api:app --port 8080
pytest -q
python -m noisecut.evaluate        # prints the eval table, exits 1 if the gate fails
```

## Technical details

- **Stack:** Python 3.11, FastAPI, standard library for retrieval and the gateway client, one static page with no build step. Container runs as a non-root user on `$PORT`, serves `GET /health`, fits in 256 MB, keeps no state.
- **Pipeline (`engine.py`):** plan -> hybrid retrieval -> drop spam -> fold near-duplicates -> drop stale -> sentence check -> rank.
  - *Plan:* the original query, a keyword form and a synonym-expanded form. With the model switch on, the gateway proposes up to two rewrites (max 8 words each; JSON or plain lines are both accepted); anything unusable falls back to the rules.
  - *Retrieval:* BM25 plus a hashed bag-of-words/bigram vector, fused with reciprocal rank across all planned queries. A page is a candidate when at least two query stems (synonyms count) are present and at least half are covered.
  - *Spam:* a score from one-word dominance, sales phrases, sales-style headlines and low word variety; at 0.6 or more the page is dropped and the signals are listed.
  - *Duplicates:* 3-word shingle Jaccard of 0.5 or more against an earlier-dated kept page; the later copy is dropped and the original is named.
  - *Stale:* older than 24 months is dropped only if newer pages remain.
  - *Sentence check:* the best sentence of a page must cover at least 60% of the query stems, otherwise the page is dropped as off-topic. Rank is 0.4 best sentence + 0.2 share of supporting sentences + 0.4 fused retrieval score.
- **Answer (`answer.py`):** the top three kept pages give numbered passages. Offline: the best sentence of each page. With the model: JSON claims `{passage, quote, answer}` (a reply cut off by the token cap keeps the claims that finished); the quote must be found in the page text (case-insensitive) and is stored with character offsets; claims that fail are dropped, and if none survive the extractive answer is used and labelled. `claim_is_valid` re-reads the offsets.
- **Eval (`evaluate.py`):** every page carries a label (original, syndicated, spam, stale, off-topic) set when the corpus was written, so the eval is a regression guard for the filters, not a benchmark of search. It reports precision@3, noise@5, recall@5 and MRR for plain BM25 top-5 versus the agent, per-class catch rates, a false-positive guard (the three listicle-titled originals must be kept) and an abstain check on two off-corpus questions. The gate is exact, and the digest is the same on every run.
- **Endpoints:** `/health`, `/guided`, `POST /search`, `/pages`, `/pages/{id}`, `/eval`.
- **Config:** `LLM_GATEWAY_URL` (default: the shared gateway). The gateway's CPU model is slow and its offline tier gives canned text; the page always shows which tier answered.
- **Known limits:** the index is 42 invented pages, so it demonstrates the method, not coverage; synonyms are a hand-written table; the 24-month and 0.5/0.6 thresholds were set on this corpus and would need retuning on real pages; no crawling.
