# usage-invoice-reconciliation-desk

A billing desk for a multi-tenant platform. It recomputes every tenant's invoice from raw usage events, finds out why the ones that are wrong are wrong, checks what an autonomous agent is allowed to ask for, and works out who pays more when prices change. The AI explains and proposes; code does the arithmetic and the deciding, and checks the AI's words before anyone sees them.

1. **Why is this invoice wrong?** Six fictional tenants, October usage. Three issued invoices differ from the recomputed amount (one delivery counted twice, an event stamped in local time that belongs to November, an upgrade the invoice never picked up). A scanner raises seven candidates with loose rules; a second pass looks at the evidence and drops the three look-alikes with the reason (two real usages that share a quantity, an approved temporary limit exception). Every finding is priced by re-running the billing engine with only that cause added, so the findings add up to each tenant's gap to the cent.
2. **Explain it.** The model writes two sentences for customer success. Code rejects it if it cites an event outside that tenant's findings, states an amount that was not computed, or names another tenant.
3. **An agent calls the platform.** "Create 2 more control planes", "turn on single sign-on", "delete every control plane and rebuild". The model proposes a structured call; code validates it against a schema and decides against the tenant's plan: allow, deny with the reason and the price of the plan that would allow it, or send to a person. A malformed model reply falls back to keyword rules, and the page says which one produced the call.
4. **Pricing change.** New overage rates take effect on 1 December. Code computes who pays more on October usage (three of six tenants), the model writes the opening, code rejects a wrong name, amount or missing date. Only finance can send; every step lands in a hash-chained audit log.

Everything is fictional and bundled in the app. Nothing real is read or sent.

**Live:** https://usage-invoice-reconciliation-desk.demo.tanglement.ai (model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. **Scan without second pass**: seven raised, four real. **Scan with second pass**: four real; the dropped ones say why.
2. Pick Birchwood Robotics and **Explain this invoice**: the duplicate delivery E-205 repeating E-203 with the same idempotency key. Then Cobalt Telecom: the event stamped 23:30 in a UTC-7 offset belongs to November.
3. Press the first agent request (Alder Bank asks for 2 more control planes): denied, 7 + 2 is over the Team limit of 5, with the price of Business. Press the Cobalt request: allowed. Press the "delete every control plane" request: needs a person.
4. **Draft the brief**, press **Try sending as an engineer** (refused), then **Approve and send as finance**.
5. **Run the offline eval** and **Show the audit chain**.

## Run locally

```bash
cd projects/usage-invoice-reconciliation-desk
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8073
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model-written text; without it the same places use templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, no database, 256 MB; state is in memory, one desk per `x-session` header (50 kept).
- **Billing engine (`billing.py`):** integer cents. Events are deduplicated on (tenant, idempotency key), kept only if the UTC instant is inside [2026-10-01, 2026-11-01). Base fee is prorated by days on each plan with round-half-up; overage is priced on the plan in force at period end.
- **Reconciler (`recon.py`):** scanner rules are same tenant, metric, quantity and day (duplicates), a non-UTC timestamp (period boundary), a mid-period plan change (proration), peak control planes above the plan limit (entitlement). The second pass requires the same key and resource for a duplicate, a UTC instant outside the period, an invoice that really charged the old plan, and no covering exception. The explanation validator checks ids, numbers and tenant names against the computed facts.
- **Agent gate (`agent.py`):** intent schema is an action from a closed set and a count from 1 to 50; anything else is rejected and the keyword parser is used. Limits and included features come from the plan table; the model never sees them.
- **Pricing brief (`notice.py`):** delta is new overage minus old overage on clean October usage at the plan each tenant is on at period end.
- **Send gate and audit (`desk.py`):** only finance sends, only after a draft whose checks passed; SHA-256 chain, a tampered entry breaks it.
- **Eval (`evaluate.py`, `truth.py`):** expected findings, look-alikes, six invoice totals, gaps, 7 explanation checks, 7 agent decisions and 4 brief checks are written by hand in `truth.py`, which the core modules never import. Gate: precision 1.0 and recall 1.0 with the second pass (precision 0.667 without it), every gap explained exactly, the unapproved send refused, the chain verifies.
- **Honest labels:** the gateway reports the tier that answered; `fallback` and `offline` are shown next to the text, and so is whether a call came from the model or the keyword rules.
- **Tests:** `tests/` covers deduplication, the period boundary, proration rounding, each dropped reason, gap accounting for every tenant, the validators, the intent schema, entitlements, session isolation, the send refusals, the audit tamper check and the gateway tiers.
