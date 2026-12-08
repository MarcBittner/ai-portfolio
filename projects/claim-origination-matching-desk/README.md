# claim-origination-matching-desk

**An agent that turns incident notices into reviewable case files, and matches people to the claims they are owed using only the data sources they have permitted.** Code decides; the model writes the memo and the plain-language summary; code checks what the model wrote; a human approves every case.

Live demo: https://claim-origination-matching-desk.demo.tanglement.ai

## What it shows

- **Origination.** A data-breach notice, a tracking-pixel disclosure or a price-fixing report goes in. Out comes a case file: the extracted facts, the legal authorities that apply, a scored list of reasons, a size estimate and a verdict (refer, ask for more facts, or decline). Declines and information requests never reach the model.
- **Human review.** Referred cases wait in a queue. Only a person can open or reject them, and every step lands in a hash-chained audit log.
- **Consent-first matching.** Pick a person, tick the data sources they permit, and see which open claims they match and what each pays. A claim that needs a source they did not permit shows as locked and the source is never read; the access log under the table proves it.
- **Evaluation and cost.** Labelled notices scored per class against a keyword baseline, a regression gate, and a cost panel showing how many notices need a model call at all.

## Try it in three minutes

1. Open the live page, choose **N-01** and press **Run**. Read the facts, the scored reasons and the memo, then press **Approve**.
2. Run **N-02** (only an email address leaked) and **N-05** (no head count). No model call is made and the page says why.
3. Matching tab: run **P-1** with all sources, untick “Travel receipts” and run again. The airline claim becomes locked and is not read.
4. Evaluation tab: per-class numbers, the baseline, the one known miss, cost per 1,000 notices and the gate.

The memo and the summary come from the shared free model gateway. The page labels the tier that answered; if the gateway is busy or offline, a fixed template is shown and labelled as such. All people, companies and amounts are invented.

## Why it is built this way

A claims product fails in three ways: it opens a weak case, it reads data it had no permission to read, or it states a number nobody can trace. So the verdict, the eligibility and every payout come from small tested functions. The model only phrases. Its output is rejected if it cites an authority that was not retrieved or states a number that is not in the facts it was given. Consent is enforced where the data is read, not in the prompt.

Run it yourself:

```
pip install -e ".[dev]"
python -m claimdesk.evaluate          # prints the table, exits 1 below the gate
uvicorn claimdesk.api:app --port 8080
LLM_GATEWAY_URL=<gateway> uvicorn ...  # optional: model-written memos
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database: state is in memory and rebuilt on start. One container, 256 MB, `GET /health`, `$PORT`.
- `origination.py`: regex and lexicon extraction, authority rules, additive scoring (`refer` at 3 or more), hard stops (limitation period, low-sensitivity data, consented tracking, not a claimable event). Settlement estimate is exposure times an assumed 5%, shown as an assumption. Integer arithmetic throughout.
- `narrate.py`: prompt built from computed facts; `validate()` rejects unretrieved `[A#]` citations and numbers absent from the prompt; fallback is a deterministic template. `llm.py` returns nothing on a gateway error, timeout or offline tier, and the UI states which path answered.
- `matching.py`: `Vault.read()` raises `ConsentError` for an ungranted source; locked claims are decided before any read. The eval drops each source in turn for every person and counts reads of the dropped source (gate: zero).
- `review.py`: queue that only accepts decisions on `pending_review`; SHA-256 chained audit log with `verify()`.
- `evaluate.py`: 17 labelled notices, per-class precision, recall and F1, a keyword baseline, 20 person/claim pairs, memo validation rate, cost per 1,000 notices with and without triage. Gate: macro-F1 0.85, refer recall 0.8, match accuracy 1.0, consent leaks 0, memo validation 1.0. The labelled set was written next to the rules, so it is a regression gate, not an accuracy claim; one case (`N-17`, a count written in words) is a known miss.
- `GET /tools` lists the four operations as tool schemas, the shape an MCP server or agent harness would wrap. The Go and AWS parts of a production stack are not part of this demo.
- Tests: `tests/test_core.py` (extraction, verdicts, validator, consent, queue, audit, gate) and `tests/test_api.py` (flow, bad input, gateway tiers with a fake gateway).
