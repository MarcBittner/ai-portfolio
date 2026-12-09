# self-hosted-data-platform-sizing-advisor

A data platform that runs inside the customer's own network (on premises or in their own cloud account) is cheaper than a SaaS platform for some workloads and not for others. This page takes a workload profile (data size, peak concurrent queries, active hours, where the data may live) and produces a plan: where to deploy, how many query nodes, the monthly cost, the saving against a SaaS platform, and whether to self-host at all. A model proposes the plan; code recomputes every number from a price table and rejects a plan that puts regulated data in the cloud, drops below the availability floor, or claims a saving the arithmetic does not give. Sending the plan is simulated.

**Live:** https://self-hosted-data-platform-sizing-advisor.demo.tanglement.ai · the prices are fictional and the workloads are made up.

## Try this (about three minutes)

1. **Claims data that may not leave the building.** Press "Run it": on-prem, 5 query nodes, $3,180/mo against $8,160/mo for SaaS (61%), with the install steps and a day-30 cost checkpoint. Press "Send plan (simulated)".
2. **A large air-gapped telemetry lake.** Same rules, bigger numbers: 10 nodes, 65% saving.
3. **Analytics that could stay in the cloud.** The honest answer: a 6% saving is under the bar, so the plan says stay on SaaS.
4. **A five-person data team.** Self-hosting costs five times more than SaaS here; the advisor says so instead of selling the install.
5. **Bad plans.** Five wrong plans (regulated data in the cloud, two nodes, on-prem nodes priced as cloud, self-hosting recommended to the tiny team, an inflated saving). Each is rejected with the reason.

## Why it is built this way

- The pitch for self-hosting is cost and keeping data in the perimeter. Both are checkable: the perimeter is a hard rule, the cost is arithmetic.
- An advisor that always says "self-host" is a sales page. This one recommends staying on SaaS when the saving is under the bar.
- The availability floor is part of the sizing, so a cheap plan cannot quietly be a plan that goes down with one node.

## Run it locally

```bash
cd projects/self-hosted-data-platform-sizing-advisor
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Price table (fictional)** in `domain.py`: node per month on-prem $420, customer-cloud $520; storage per TB per month on-prem $9, customer-cloud $23; SaaS = concurrent queries x active hours x 30 x $0.90 plus $23 per TB.
- **Sizing:** one query node per 4 concurrent queries, never fewer than 3 nodes. Deployment is on-prem when the data must stay on premises, otherwise the customer's cloud account.
- **Recommendation:** self-host only when the saving is at least 50%.
- **Verifier:** perimeter, availability floor, node count, monthly cost, saving and recommendation all equal the recomputed values.
- **Shared model:** the plan comes from the shared gateway; the UI labels the tier that answered, and falls back to the rule-derived plan when the reply is unusable.
