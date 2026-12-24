# claim-origination-matching-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://claim-origination-matching-desk-demo.tanglement.dev

![claim desk screen with a referred data-breach case](docs/screenshot.png)

A company that files consumer claims has to decide which data breaches and privacy violations are worth a case, and who is owed money from each one. This desk reads an incident notice, drafts a case file for a person to approve, and matches people to open claims using only the data sources they have permitted. All people, companies and amounts are invented.

## Try it

1. On **1 Origination**, leave **Notice** at **N-01** and press **Run**. The case shows **refer**, the extracted facts, the scored reasons, the legal authorities and a memo. Press **Approve and open case**.
2. Press **1 Origination** again, set **Notice** to **N-02** and press **Run**, then do the same with **N-05**. One is declined and one asks for more facts, with no model call.
3. Press **3 Matching**, leave **Person** at **P-1** and press **Run match**. Then untick **Travel receipts** and press **Run match** again. The airline claim turns **locked** and the travel data is not read.
4. Press **4 Evaluation and cost**. It shows scores per class, a keyword baseline, the one known miss, the cost per 1,000 notices and the pass or fail gate.

## Why it is built this way

- The verdict, the eligibility and every payout come from small tested functions, so each number can be traced.
- The model only writes the memo and the summary. Code rejects text that cites an authority that was not retrieved or states a number that is not in the facts. If no model answers, a fixed template is shown and labelled.
- Consent is enforced where the data is read, not in the prompt.
- A person approves every referred case, and each step lands in a hash-chained audit log.

## Technical details

- Python 3.11, FastAPI, one static page, no database: state is in memory and rebuilt on start. One container, 256 MB, `GET /health`, `$PORT`.
- `origination.py`: regex and lexicon extraction, authority rules, additive scoring (`refer` at 3 or more), hard stops (limitation period, low-sensitivity data, consented tracking, not a claimable event). Settlement estimate is exposure times an assumed 5%, shown as an assumption. Integer arithmetic throughout.
- `narrate.py`: prompt built from computed facts; `validate()` rejects unretrieved `[A#]` citations and numbers absent from the prompt; fallback is a deterministic template. `llm.py` returns nothing on a gateway error, timeout or offline tier, and the UI states which path answered.
- `matching.py`: `Vault.read()` raises `ConsentError` for an ungranted source; locked claims are decided before any read. The eval drops each source in turn for every person and counts reads of the dropped source (gate: zero).
- `review.py`: queue that only accepts decisions on `pending_review`; SHA-256 chained audit log with `verify()`.
- `evaluate.py`: 17 labelled notices, per-class precision, recall and F1, a keyword baseline, 20 person/claim pairs, memo validation rate, cost per 1,000 notices with and without triage. Gate: macro-F1 0.85, refer recall 0.8, match accuracy 1.0, consent leaks 0, memo validation 1.0. The labelled set was written next to the rules, so it is a regression gate, not an accuracy claim; one case (`N-17`, a count written in words) is a known miss.
- `GET /tools` lists the four operations as tool schemas, the shape an MCP server or agent harness would wrap. The Go and AWS parts of a production stack are not part of this demo.
- Tests: `tests/test_core.py` (extraction, verdicts, validator, consent, queue, audit, gate) and `tests/test_api.py` (flow, bad input, gateway tiers with a fake gateway).

Run it:

```sh
docker build -t claim-desk . && docker run -p 8080:8080 claim-desk
```
