# distributor-order-intake-queue

Turns emailed purchase orders into ERP-ready lines, and keeps doing it when a big new customer arrives, the ERP errors and workers crash.

**Live:** https://distributor-order-intake-queue.demo.tanglement.ai (all data is made up).

## Try it (about three minutes)

1. The page opens on a plumbing order. Press **Read order**. Clear lines are matched and priced. "PEX tubing 1/2" comes in red and blue, so the order is held; the model suggests one from the hint in the email and you confirm it by clicking.
2. Try the other two sample emails, or type your own lines as `quantity description`.
3. Under **Onboard a big customer**, press **Run the surge**. 400 orders land at once while three existing customers keep ordering. Nothing is lost or duplicated, and the existing customers barely wait.
4. Untick **fair share per customer** and run again: the existing customers now wait behind the whole backlog.
5. Untick **one ERP order per PO** and run again: every crash after an ERP write becomes a duplicate order.

## Why it is built this way

A wrong item ships the wrong part to a job site, so code decides only what it is sure of. The model gets one narrow job, choosing between candidates the code found, and its choice is never applied without a person.

Growth breaks the queue before it breaks the matching. One large customer onboarding should not slow everyone else down, and a worker that dies halfway must not create the same order twice or drop it.

## Run it

```bash
pip install -e ".[dev]"
uvicorn orderintake.api:app --port 8080    # set LLM_GATEWAY_URL to use a model
pytest -q
```

## Technical details

- `intake.py`: reads quantity and sizes (12/2, 3/4, 3 ton, 20 A) with rules. A catalog item whose declared size conflicts with the line is excluded. One clear winner is *matched*; a tie is *needs a person*; nothing is *not in catalog*.
- The model call goes through a shared free gateway, at most three per order. A reply that is not one of the offered options is dropped. The page names the model that answered, or says it was unavailable.
- `queue.py`: a SQLite job table with leases (30 s), exponential backoff, five attempts and then a dead-letter state. The ERP side has a unique key on customer and PO, which makes a replay after a crash harmless.
- Fair share picks the customer with the fewest orders in flight, then the oldest order.
- Time, ERP errors and crashes are simulated with a fixed seed, so a run takes milliseconds and the same settings give the same numbers. The SQL is real.
- Limits: a 22-item catalog, a single process, and no real ERP. At production size the same claim query would run on Postgres with `FOR UPDATE SKIP LOCKED`.
