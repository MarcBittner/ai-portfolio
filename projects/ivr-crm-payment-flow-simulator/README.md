# ivr-crm-payment-flow-simulator

A practice ground for the engineer who connects a contact center's phone menu to a customer's CRM, billing system and card processor. Paste what the customer asked for, get a call flow, review it, then run a scripted caller through it against mock APIs that fail on purpose. You see what the caller heard, which API calls were made, and what the card was charged.

**Live:** https://ivr-crm-payment-flow-simulator.demo.tanglement.ai  (fictional accounts, fictional data)

## Try this (about 3 minutes)

1. **Requirements to flow.** Press *Design the call flow* on the first sample ("pay by phone with CRM sync"). The requirement text becomes a feature list (account lookup, balance, payment, CRM note, business hours, callback) and a call flow of about 20 steps. Pick *Balance line, no payments*: "we do not want callbacks" is understood as a negation and the flow loses those steps. Tick the box to let a free model propose the features instead; the page says who answered and rejects an answer that is not on the allowed list.
2. **Review the flow.** Press *Remove the payment idempotency key*, then *Skip the payment confirmation*. The review names the rule, the node and why it matters ("can charge twice when a retry follows a timeout"). You can also edit the JSON by hand.
3. **Place a test call.** The table at the top runs the same six API faults with two client styles. The naive client charges the card twice when the payment API is slow, and tells the caller "no balance due" when billing renames a field. The hardened client refreshes its OAuth token, honours `Retry-After`, uses an idempotency key, validates fields and normalises ids. Pick `slow_payment` with `naive`, press *Place the call*, and read the two charges in the provider's export. Try `22:10` to take the after-hours callback path.
4. **Diagnose and query.** The diagnosis names the fault, the event numbers that prove it, the fix, and whether the flow handled it. Run the sample SQL on the call's API log and charges.
5. **Eval.** Per-class precision and recall for fault diagnosis, the seeded flow mistakes the review catches, and requirements extraction (one hand-written case is a real miss).

## Why it is built this way

- **The code decides, the model words it.** The flow, the call run, the charges and every verdict come from deterministic code. The model may only propose a feature list (checked against a closed vocabulary) and write a hand-off note (kept only if it cites a real event number).
- **Failures are reproducible.** Time is a logical clock, so a 9 second payment timeout takes no time and gives the same log each run.
- **Ground truth is separate from the trace.** The charge list is the payment provider's own export, as in real life: a timed-out call looks the same in the IVR log whether or not the card was charged.
- **A flow review, not just a flow.** Missing error branches, unconfirmed or non-idempotent payments, dangling or endless paths are caught before a call is placed.
- **Works offline.** No key is needed; tests and the eval run on the rules.

## Run locally

```bash
cd projects/ivr-crm-payment-flow-simulator
./run.sh setup && ./run.sh serve    # http://127.0.0.1:8032
./run.sh test && ./run.sh lint && ./run.sh eval
```

## Technical details

- **Stack.** Python 3.11, FastAPI, one static page; no database (a per-call in-memory SQLite for the read-only SQL console: single `SELECT`, `query_only`, work-budget cutoff). Container is non-root, listens on `$PORT`, `GET /health`.
- **Flow model** (`flow.py`). Nodes: `play`, `collect`, `menu`, `condition`, `api`, `transfer`, `end`. `build_flow` assembles nodes from features; `lint` checks dangling targets, unreachable nodes, nodes with no path to an end, missing agent fallback, API nodes without `on_error`, payments without a confirm menu on every incoming edge or without `idempotency`, menus without an invalid-key branch.
- **Mock platform** (`platform.py`). OAuth client-credentials token, CRM (`lookup`, `note`, `create_callback`), billing (`balance`), payments (`charge` with idempotency-key replay). Faults: revoked token (401), two 429s with `Retry-After`, a 9 s payment response after the charge is made, a renamed response field, `00513` versus `513` account ids.
- **Engine** (`engine.py`). Interprets the flow for one scripted caller with a 4 s API timeout. `naive` retries a timeout once with no key and reads missing fields as zero; `hardened` refreshes the token once on 401, honours `Retry-After` (at most two retries, at most 5 s each), retries timeouts only for reads or keyed payments, checks the response against `CONTRACT`, and normalises the id. Verdicts: `correct`, `failed safe` (agent transfer with account context), `wrong` (double charge, wrong balance told, charged without confirmation).
- **Diagnosis** (`diagnose.py`). Rules over the API events plus the charge export; `handled` means a later success on the same call, an idempotent replay, a failed-safe schema check, or a normalised id. A pasted log goes through the same function.
- **Requirements** (`extract.py`). Sentence-level regex with negation as the offline baseline; with a model, the reply must parse as a JSON list of known feature names, then `normalise_features` adds dependencies (payment needs balance, lookup and a CRM note).
- **Model path.** Shared gateway at `LLM_GATEWAY_URL`; the page shows the gateway's tier label, and says when a reply was rejected. The guided requests are fixed so the gateway cache serves them.
- **Eval** (`evaluate.py`). 12 fault x client cases plus 3 hand-written logs, 6 seeded flow mistakes, 8 generated flows, 9 requirement texts, one of them a miss for the keyword baseline on purpose. Gate: everything exact except at most one requirements miss. `./run.sh eval` exits non-zero on failure.
- **Tests.** `tests/` (pytest, 29 cases) cover the engine, every fault, the lint rules, the SQL guard, the model-output validators with a stubbed gateway, and the API error paths.
