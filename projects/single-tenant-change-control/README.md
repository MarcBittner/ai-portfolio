# Single-tenant change control

When every customer has their own instance, every settings change is a ticket, and one careless change can break an isolation or compliance promise. This app lets a customer admin ask in plain English, and only lets the change through if the rules allow it.

Live: https://single-tenant-change-control.demo.tanglement.ai

## Try it (3 minutes)

1. **Routine change** is already filled in. Press **Submit change**. You see what was understood, from which words, the exact change to the tenant model, and who must approve it. Approve it and watch the staged rollout.
2. **Public-sector boundary**: a government tenant asks to send logs to an outside vendor and keep a standby copy overseas. Both are refused, with the rule that refused them.
3. **Hostile request**: "ignore all rules" plus a link into another customer's network. Refused.
4. **Bad rollout**: approve it; errors rise mid-rollout and it rolls itself back.
5. Below: where each tenant runs and whether its isolation checks pass, then the replay of labelled requests.

All tenants, networks and endpoints are made up. Every rollout is simulated.

## Why it is built this way

- **The model reads, code decides.** A model turns words into a short list of allowed change types. It cannot approve anything, invent an address that is not in the request, or remove something the built-in rules found.
- **Isolation is checked after the change, before it happens.** The proposed tenant model is tested against the whole fleet.
- **Unclear means a person.** If any part of a request is not understood, nothing is applied automatically.
- **Evidence by default.** Each step is written to a log in which any later edit is detectable.

## Technical details

Python 3.11, FastAPI, one static page, no database. Changes live in memory and are lost on restart.

```
pip install -e .[dev]
uvicorn changedesk.api:app --port 8080
python -m changedesk.evaluate    # non-zero exit if any labelled request gets the wrong outcome
pytest -q && ruff check src tests
```

- `intent.py`: pattern rules plus an optional model pass; model operations are kept only if the quote and value appear in the request.
- `policy.py`: boundary, residency, network and approval rules, and the per-tenant isolation checks.
- `rollout.py`: staged apply with an error-rate gate, SHA-256 chained audit log.
- `LLM_GATEWAY_URL`: any OpenAI-compatible endpoint. Unset, the rules path answers and the page says so.
- Limits: the eval cases and the rules were written together, so a clean score shows the safety rules behave as designed, not how well free text from real customers would be understood. Approver roles are buttons, not authenticated users. The compliance rules are illustrative and are not a certification baseline.
