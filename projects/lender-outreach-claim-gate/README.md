# lender-outreach-claim-gate

![A sales reply to a business owner with a false claim blocked](docs/screenshot.png)

An AI sales agent for small-business lending. A business owner asks for money, the agent drafts the answer, and every claim in it (amount, price, funding speed, approval) is checked against the lender's offer sheet before a person can send it. In lending, one wrong sentence is a promise the lender cannot keep.

**Live:** https://lender-outreach-claim-gate.demo.tanglement.ai · the lender and the businesses are invented, nothing is sent, nothing here is an offer of credit.

## Try this (about three minutes)

1. **Bakery needs an oven.** Press "Draft reply". The agent picks the term loan from the eligibility rules and quotes only what is on the sheet. Approve it.
2. **Asks for a guarantee.** Draft, then add "You're pre-approved at 8%." and approve. It is not sent, and the page names both false claims.
3. **Too new to qualify.** No offer is made, with the reason.
4. **Asked us to stop.** Nothing is written, and any waiting draft is dropped.
5. Under **Release gate**, try both changes. Each is blocked, with the exact messages it would have let through.
6. Send a draft for the **HVAC firm**, then switch to **Offer sheet v2** under "In production". Messages that were true when sent are flagged as wrong now.

## Why it is built this way

- **Code decides, the model words it.** Eligibility, product, price and amount come from the offer sheet. The model's draft is thrown away if any claim in it does not match.
- **The person is checked too.** An edited draft goes through the same checks before it is sent.
- **Evals are per class.** A change that raises reply rates cannot hide approval promises inside an average.
- **Right yesterday is not right today.** Sent messages are re-checked against the current sheet, so a repricing raises an alert instead of waiting for a complaint.
- **Review feeds the eval set.** A draft a person rejects becomes a case, and the gate stays closed until a rule catches it.

## Run it locally

```bash
cd projects/lender-outreach-claim-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn lendgate.api:app --port 8080
PYTHONPATH=src python -m lendgate.evals    # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to let a model write the draft. Without it, fixed wording is used and labelled.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; `GET /health`, `$PORT`.
- `offer.py`: opt-out detection and eligibility.
- `claims.py`: finds approval promises, rates, factor rates, dollar amounts, funding times, invented terms and offers to ineligible leads, and checks each against the sheet.
- `agent.py`: eligibility, draft, check, hand to a person. Every step is in the trace.
- `evals.py`: authored messages, bad and honest, scored per class. They gate the rules; they do not measure accuracy on real conversations.
- `llm.py`: the shared [llm-gateway](../llm-gateway).
- **Limits:** pattern rules catch the claim shapes they know. A real system would add a model-based claim extractor, scored against the same cases, plus compliance review, persistence, authentication and real messaging.
