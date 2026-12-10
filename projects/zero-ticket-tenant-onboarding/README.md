# zero-ticket-tenant-onboarding

A product team asks for a cloud environment in plain English and gets one without filing a ticket: an Azure landing zone, an AKS namespace with a quota, access groups, a repository from a template, dashboards, a cost budget and an AI token budget. Risky requests are refused, unusual ones go to one named approver, and every tenant has an owner and a way to be retired.

**Live:** https://zero-ticket-tenant-onboarding.demo.tanglement.ai. All data is synthetic and nothing touches a real cloud.

![Request turned into a tenant](docs/screenshot.png)

## Try it in three minutes

1. Keep **New team, no ticket** and press **Send request**. The message is read into a tenant spec, with where each value came from. All guardrails pass. Open the eight steps to see the Terraform and YAML, then press **Provision**.
2. Pick **Production with patient data**. It needs approval: patient data in production, and a token budget above the self-service cap. The requester cannot approve their own request.
3. Pick **Risky ask**. Owner access, a public data store, logging switched off and no named owner are each refused, with the SOC 2 / ISO 27001 control they would break.
4. Open **Fleet, cost and lifecycle**. Every tenant shows its owner, cloud and AI spend forecast against budget, cluster version and idle time. **Upgrade** one that is behind, **Retire** one nobody owns, and read the audit log.
5. Open **How often the guardrails are right**. Results per class, including the requests it gets wrong.

## Why it is built this way

- **Guardrails, not gates.** The standard request needs no person. Approval is reserved for the few cases where a person adds something.
- **The model reads; code decides.** A language model helps turn prose into fields, but a value is kept only if the request text supports it. Whether a request is allowed is plain code.
- **Cost has an owner from the first minute.** The budget, cost tags and token cap are created with the tenant, not added after the first surprising bill.
- **Retiring is part of onboarding.** Access, keys, resources and the repository all have a defined exit.

## Technical details

- Python 3.11, FastAPI, one static page. `src/tenantdoor/`: `intake.py` (request to spec), `policy.py` (guardrails), `plan.py` (Terraform and YAML per step), `fleet.py` (showback, forecast, lifecycle), `audit.py` (hash-chained log).
- The model is reached through a shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`). With no gateway the pattern rules read the request alone, and the page says so.
- Step durations, the 11-day ticket baseline, the token price and the tenant fleet are made-up figures for the demo, not measurements.
- The evaluation set is small and hand-written (14 requests). The text check misses reworded risky asks; real enforcement belongs in Azure Policy and role-based access.
- State is in memory, per browser session.

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
PYTHONPATH=src uvicorn tenantdoor.api:app --port 8080
```
