# biotech-filing-alert-desk

A small pipeline that reads the news an investor in therapeutics companies has to watch (press releases, SEC filings, regulator pages, earnings-call transcripts) and turns each item into a ranked alert. It works out which company the item is about, pulls out the trial facts with the exact text each one came from, folds the second copy of the same news into the first, and scores how much it matters. A live stream, a sortable table, a document viewer with highlighted evidence, an eval table and an MCP endpoint all read the same alerts.

**Live:** https://biotech-filing-alert-desk.demo.tanglement.ai. Every company, drug and number is made up.

## Try it in three minutes

1. Press **Start live stream**. Twenty-two items arrive in time order; the table and the weekly chart fill in.
2. Click the **Phase 3 ORCHID-2** alert. Each highlighted piece (company, phase, drug, sample size, p-value, outcome, indication with a code) is a character span that was read back from the text.
3. The company filed the same news again as an SEC form. It shows as **+1 duplicate** under the press release instead of a second alert.
4. Click **Calder announced a $75 million offering**. Two companies share that name, so the system **abstains** and says so. Click **Calder Biologics (CLDB) priced...**: the full name resolves.
5. Click the **clinical hold lifted** page. It uses a company's old name after a rename, so it is flagged `stale_alias` but resolved to the renamed company. Items dated before the rename resolve cleanly; the acquired-company name follows the acquirer after the deal date.
6. Click **Write analyst note**. The page says which tier answered (a small CPU model, an offline text, or the template used when no model answered). A note that uses a number not in the source is rejected.
7. Press **Run eval** (per event class, entity resolution, abstention, field extraction, span read-back, duplicates, note grounding) and **Call search_alerts** (the same alerts through MCP). Paste your own press release in the box on the left.

## Why it is built this way

- Code decides, the model narrates. Entity, fields, event type, severity and duplicates come from tested rules. The model only writes a one-sentence note and, for text no rule fits, suggests an event type that is shown but never applied.
- Aliases have dates. "Which company is this?" depends on when the text was published, so a rename or an acquisition changes the answer without rewriting history.
- Every extracted field carries its span. A field that does not read back from the text is dropped, so the viewer can always show the evidence.
- Abstain rather than guess. Ambiguous names and unknown companies go to a review state.
- The page, the tests and the eval run with no model at all.

## Run it

```bash
cd projects/biotech-filing-alert-desk
pip install -e ".[dev]"
uvicorn bioalert.api:app --port 8060      # open http://127.0.0.1:8060
pytest -q
python -m bioalert.evaluate               # exit 1 if a gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- Python 3.11, FastAPI, one static page (plain JavaScript, no build step), no database. All state is the in-memory result of running `pipeline.run` over the bundled items at start. Container: non-root, `$PORT`, `GET /health`, 192 MB.
- `pipeline.py`: `resolve` (dated alias table, shared-alias detection, first named company is the subject, stale-alias fallback), `extract` (regex fields with spans plus a small illustrative indication-code table), `classify` (weighted keyword scores, below 3 is `other` and flagged `needs_review`), `severity`, `quotes` (timestamped speaker turns with guidance language), `run` (duplicate folding: same entity, within 72 h, token Jaccard of at least 0.6).
- `llm.py` / `enrich.py`: gateway calls at `temperature 0`, 60 tokens for the note and 6 for the type; `grounded` (digits subset, at most 240 characters) and `one_type` (vocabulary) gate the replies; any gateway error falls back to a template and says so.
- `api.py`: `/api/alerts`, `/api/stream` (server-sent events replaying the feed), `/api/items/{id}`, `/api/items/{id}/note`, `/api/ingest` (ephemeral, nothing stored), `/api/eval`, `/mcp`.
- `mcp.py`: stateless JSON-RPC 2.0 over HTTP: `initialize`, `ping`, `tools/list`, `tools/call` with `search_alerts`, `get_item`, `resolve_entity`.
- Eval: 22 hand-written items with gold labels (two are deliberately missed by the rules, so event and severity accuracy are 0.909 against 0.85 gates), 6 grounding cases. The set is small and written by the author; treat it as a regression gate, not as accuracy.
- Not in scope: real feeds, speech-to-text (transcripts arrive already speaker-labelled), a real clinical terminology (the codes are made up), a database, and a React/TypeScript front end. A production version would put a queue and an idempotent write (`(source, document id)`) between ingestion and enrichment.
