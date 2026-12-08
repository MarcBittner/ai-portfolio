# pay-app-reconciliation-agent

An accounts-payable check for construction pay applications. A subcontractor's monthly bill is read and checked against the budget, the approved change orders, the accounting system's ledger and the lien waiver. Code does every calculation. The model does two small jobs: it picks the budget line for a vaguely named bill line, and it writes a two-sentence summary. Both are checked.

**Live:** https://pay-app-reconciliation-agent.demo.tanglement.ai (synthetic data only).

## Try this (about 3 minutes)

1. Open the page. "Clean pay application" is loaded. Press **Run reconciliation**: no findings, decision APPROVE. Press **Release payment**: it goes through and is written to the audit line.
2. Pick **Billing errors** and Run. Four seeded mistakes are found with the line they are on and the numbers both ways: a line total off by $1,000, retainage at 5% instead of the contract's 10%, a line billed past its scheduled value, and previous billing that disagrees with the ledger. Press **Release payment** with no reason: refused (HTTP 409). Type a reason of 15 characters or more and release: it goes through marked as an override.
3. Pick **Change orders, lien waiver and vague line names** and Run. A pending and an unknown change order are caught, the lien waiver is short by $2,000 and unsigned. Two line names ("Roof equipment startup", "Balancing and commissioning") fit two budget lines each: the mapping table shows which was decided by rules and which by the model, and who answered.
4. Edit any amount in the text box and Run again. A change you make is caught or accepted by the same code, not by the model.
5. Open **Eval and gate**, press **Run eval**, then switch off one check (for example OVERBILL) and run again: the gate fails and the seeded defect row shows what went undetected.

If the shared free model is busy or on its offline tier, the page says so and the rule-based answer is used and flagged. A small model answering is labelled as such.

## Why it is built this way

Agents that read and act on a customer's money have to be right about the customer's actual numbers. So the model is kept away from numbers: it never calculates and it may only choose among candidates the rules hand it. A summary that quotes a dollar figure code did not compute is thrown away and replaced. Releasing payment over a finding needs a written reason and is audited. The deterministic path also runs the eval, so a regression shows up without calling a model.

## Run locally

```bash
cd projects/pay-app-reconciliation-agent
pip install -e ".[dev]"
uvicorn payapp.api:app --port 8080      # set LLM_GATEWAY_URL to use a model
pytest -q
python -m payapp.evals                    # exits 1 below the gate
python -m payapp.evals --disable=OVERBILL
```

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, stdlib client for the shared LLM gateway. State (audit log, recent results) is in memory; the ledger, budget and change-order register in `data.py` stand in for the tables a Postgres-backed ERP sync would provide.
- **Parser** (`parse.py`): fixed-format text, strict. A malformed amount or missing block raises a 422 with the reason; nothing is guessed.
- **Money:** integer cents throughout (`data.py`); retainage uses integer division, matching how a ledger rounds down.
- **Checks** (`recon.py`): line arithmetic, scheduled value, over-billing, previous billing versus ledger per line and in total, retainage rate and amount, total completed, change order exists / is approved / amount matches register, lien waiver amount / signature / through-date. Each finding carries severity, location and the figures on both sides. Findings on a line whose mapping is unconfirmed are marked.
- **Mapping** (`mapping.py`): IDF-weighted token overlap against budget names and keywords. A clear winner is final. A near tie is sent to the model with the candidates only; an answer outside them, or no answer, falls back to the top rule match and flags the line.
- **Summary** (`narrate.py`): the prompt carries only code-computed figures. Every `$` amount in the reply must be in the set of computed figures (totals and finding evidence), otherwise a template sentence replaces it and the note says why.
- **Eval** (`evals.py`): 22 labelled line descriptions (confident precision, coverage, candidates-hold-truth) and 11 seeded documents (one per defect plus a clean one, with RETAINAGE's known knock-on WAIVER_AMOUNT) for detection precision and recall. Gates are 1.0 except coverage 0.85. Every check has a test showing the gate fails when it is disabled.
- **API:** `GET /health`, `GET /api/scenarios`, `POST /api/reconcile`, `POST /api/decide`, `GET /api/eval?disable=`.
- **Limits:** one subcontract and one document format; no PDF or OCR step; the model is small, so ties may be answered wrongly, which is why the rule fallback and flagging exist. A line like "Controls startup and training" scores as closeout with high confidence: the rules, not the model, own that error, and the eval set shows where the margin sits.
- **Deploy:** Dockerfile, non-root, `$PORT`, read-only root filesystem, 256 MB; `oracle.conf`.
