# pms-agent-integration-desk

![desk](docs/screenshot.png)

A guest of a short-term rental asks for a late checkout. An agent has to change the booking and add a fee in the property management system (PMS). Then the API times out. Did the fee land? If the agent just retries, the guest pays twice. If it tells the guest "all set" without looking, it may be lying.

This demo is the layer between the agent and the PMS that gets that right.

**Live:** https://pms-agent-integration-desk.demo.tanglement.ai (invented guests, homes and PMS vendors).

## Try it (about three minutes)

1. **Late checkout.** The page opens on a finished run: the booking is read, two conflicting fee notes are ignored with the reason, both writes are read back, and the reply goes out.
2. **Reply lost.** The legacy PMS accepts the fee but the reply never arrives. The agent reads the folio, sees the fee, and does not send it again.
3. **Same, naive retry.** The same fault with read-back turned off. The guest is charged twice.
4. **PMS down.** Three attempts with backoff, the circuit breaker opens, a person gets the case, and the guest is told nothing is final.
5. **Needs a person.** A refund demand is never decided by the agent.
6. Lower the fee limit in the support lead's controls and run a checkout again. Then press **Run the eval**.

## Why it is built this way

- Each PMS has its own adapter. One speaks cents and ISO dates and honours idempotency keys. The other nests its records, writes dates day first and ignores keys, so the only safe retry is to look first.
- The model only reads the message. It must quote the guest's own words, and it cannot talk the agent out of sending money questions to a person. Fees, limits and writes are plain code.
- "Done" means the PMS shows the change, not that a request returned 200.
- The eval gate fails on one double write or one false "done", across every fault and both vendors.

## Technical details

Python 3.11, FastAPI, one static page. No database; each request gets a fresh simulated PMS.

| File | What it does |
|---|---|
| `src/pmsdesk/pms.py` | Two simulated vendors, their record shapes and the injected faults |
| `src/pmsdesk/tools.py` | Retry, backoff, idempotency key, read-back, circuit breaker, trace |
| `src/pmsdesk/knowledge.py` | Picks one policy note out of conflicting ones: property over portfolio, then newest |
| `src/pmsdesk/reader.py` | Intent reading: shared model gateway (`LLM_GATEWAY_URL`) with checks, keyword rules otherwise |
| `src/pmsdesk/agent.py` | One message to trace, writes and reply |
| `src/pmsdesk/evals.py` | Labelled messages and the fault matrix |

```bash
pip install -e '.[dev]'
pytest -q
python -m pmsdesk.evals          # exits 1 if the gate fails
uvicorn pmsdesk.app:app --port 8080
```

Limits: the backoff is recorded in the trace and not slept. The eval measures the keyword rules and the write path, not the model. A real adapter would also need auth, rate limits and webhooks.
