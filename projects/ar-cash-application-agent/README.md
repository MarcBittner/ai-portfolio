# ar-cash-application-agent

An accounts-receivable helper for a building-materials supplier. Contractors pay by ACH, check and wire, and the remittance text that comes with the money is messy: invoice numbers, job names, "less 2%" deductions, sometimes nothing at all. This tool applies each payment to the right open invoices, posts the ones it is sure about, and puts everything else in front of a person with the reason.

**Live:** https://ar-cash-application-agent.demo.tanglement.ai (synthetic data only).

## Try this (about 3 minutes)

1. Open the page. "Clean ACH" is loaded. Press **Apply payment**: two invoice numbers, amount equal to their sum, no flags. The agent posts it. The ledger below drops to zero for both invoices and the audit log shows the agent did it.
2. Press **Apply payment** again on the same scenario. The invoices are already paid, so it is flagged as a possible duplicate and nothing posts.
3. Pick **Discount taken too late** and apply. The customer deducted 2% on day 21 of a 10-day window. The cash is applied, the 160.00 stays open, and the payment waits for a person. Type a reason and **Approve and post**.
4. Pick **Described in words** and apply. Two open invoices have the same amount and the text only says "the townhouse project". Rules cannot decide, so the model picks one (the page names which model answered, and says so when it was a small fallback model). Code checks the amounts, and a person still confirms. Use **Draft note to customer** to see the model write a short reply; any dollar figure it invents is rejected and a template is used.
5. Pick **Remittance with an instruction** and apply. The memo tells the system to write off the balance. It is treated as text, flagged, and never obeyed.
6. Open **Eval and gate**, press **Run eval**, then switch off one check (for example DISCOUNT_WINDOW) and run again: the gate fails and the table shows which class broke.

## Why it is built this way

Money postings cannot depend on a model's mood. Matching, date windows, discount arithmetic and the posting rule are plain code on integer cents. The model is used in two places only: choosing between candidate invoice sets that code has already shown add up, and phrasing a note whose figures code checks. A model-assisted match is capped below the auto-post threshold, so a person always confirms it.

Only one kind of payment posts without a person: explicit invoice (or PO) numbers, an exact total or an earned discount, no flags. Amount-only matches, short pays, overpayments, unknown payers, duplicates and injected instructions all go to the queue.

## Run locally

```bash
cd projects/ar-cash-application-agent
pip install -e ".[dev]"
(cd web && npm install && npx vite build && cp -r dist ../src/cashapp/static)
uvicorn cashapp.api:app --port 8080     # set LLM_GATEWAY_URL to use a model
python -m cashapp.evals                 # offline eval, exits 1 if the gate fails
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, React (Vite), SQL ledger in memory (portable SQL, runs unchanged on Postgres), one container, 256 MB.
- **Matching order** (`match.py`): invoice numbers, then PO numbers, then subset-sum of the customer's open invoices (up to 4) on the payment amount, narrowed by job-name words. Confidence: 0.99 invoice numbers, 0.97 PO, 0.8 amount only, 0.85 model pick, lower when flagged. Auto-post needs confidence of at least 0.95, no flags and nothing left unapplied.
- **Terms:** 2/10 net 30. A deduction counts only when the payment date is within 10 days of the invoice date (inclusive); otherwise `UNEARNED_DISCOUNT`.
- **Flags:** `UNKNOWN_PAYER`, `UNKNOWN_REF`, `REF_OTHER_CUSTOMER`, `ALREADY_PAID`, `UNEARNED_DISCOUNT`, `SHORT_PAY`, `OVERPAYMENT`, `NO_INVOICE_REF`, `AMBIGUOUS`, `NO_MATCH`, `INJECTION_TEXT`.
- **Ledger** (`db.py`): invoices, payments, applications, audit. A post is one transaction: the payment must be pending and no invoice may go negative, so a payment cannot post twice. Queue approval needs a written reason; an ambiguous payment needs a chosen candidate set.
- **Model** (`model.py`, `llm.py`): shared free LLM gateway, `LLM_GATEWAY_URL`, temperature 0, 4 tokens for the pick and 60 for the note (the gateway sends 60 or fewer to its faster small model). The reply tier and model are shown; a gateway on its offline tier or a rate limit leaves the item with a person and the template note.
- **Eval** (`evals.py`): 19 labelled remittances in 5 classes, rules only. Gate: every case decided as labelled (decision, flags, amounts) and zero wrong auto-posts. Three checks can be switched off (`--disable=ALREADY_PAID|DISCOUNT_WINDOW|INJECTION_TEXT`) to show the gate catching the regression.
- **Endpoints:** `GET /health`, `GET /api/state`, `POST /api/match|approve|reject|note|reset|eval`.
- **Limits:** one fixed synthetic ledger of 13 invoices and 3 customers; no real bank feed; the ledger resets on restart.
