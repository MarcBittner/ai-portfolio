# advance-statement-underwriter

A cash advance lender gets a business's bank statements and has to answer: offer, decline, or have a person look. This page reads the statement and answers, and shows the exact lines behind every rule. The AI has one job, suggesting what an unclear deposit is, and nothing it says changes a number until a person accepts it.

**Live:** https://advance-statement-underwriter.demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **Healthy bakery** is already loaded: *OFFER*. Click **Monthly sales** to see the deposits that were counted; the transfer from the owner is not one of them. Press **Approve offer** to see the CRM note and email draft that would go out (simulated).
2. **Two advances already**: *DECLINE*. Click **Other advances being repaid** to see the daily debits to two funders. Their incoming wires are not counted as sales.
3. **Unclear deposits**: *REFER*. Press **Ask the AI what these are**, then set each deposit to *sales* yourself. The decision is recomputed and turns into an offer.
4. **Instruction hidden in a memo**: *REFER*. A deposit description tells the AI to approve the file. It is never sent to the model, and the file goes to a person.
5. **Edited statement**: *REFER*. One deposit was raised without fixing the balances, and the page names the line.

You can also edit the statement text and press **Underwrite this text**.

## Why it is built this way

- A model that misreads one digit can approve a bad loan, so parsing, sums, rules and the offer are plain code with tests.
- Statements are written by strangers. Their text is treated as data, and a line that talks to the AI sends the file to a person.
- The model is useful exactly where rules run out: a wire from an unfamiliar name. Its answer is a suggestion with a reason, checked for shape before it is shown.
- Approval recomputes the offer on the server, so the browser cannot send its own figures.

## Run it locally

```bash
cd projects/advance-statement-underwriter
pip install -e ".[dev]"
PYTHONPATH=src uvicorn underwriter.api:app --port 8080
PYTHONPATH=src python -m underwriter.evaluate   # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on model suggestions. Decisions are identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`. Built with Claude Code.
- **Input:** text lines `date | description | amount | balance` plus an opening balance, the output of a PDF-to-text step (not included here).
- **Rules** (`engine.py`, thresholds are illustrative): running balance reconciles line by line; monthly sales at least $15,000; average daily balance at least $3,000; at most 3 bounced items; at most 1 other advance; at most 12% of monthly sales going to other advances. Offer is 0.8 of monthly sales, rounded down to $1,000, at a 1.35 factor over 126 business days.
- **Model guardrails** (`suggest.py`): only unrecognised deposits are sent, at most six; replies must name asked lines once each with an allowed label, otherwise the built-in answer is shown and labelled as such.
- **Eval:** 7 labelled decisions and 4 bad model replies, `python -m underwriter.evaluate`.
