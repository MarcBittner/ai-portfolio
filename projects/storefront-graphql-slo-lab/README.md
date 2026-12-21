# storefront-graphql-slo-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![Reliability tab after an orders-service outage: error budget spent, fast-burn page firing, breaker and structured logs](docs/screenshot.png)

A retail storefront back end in miniature. One GraphQL schema sits in front of six upstream services (orders, catalog, returns policy, inventory, shopping lists, Pro accounts) and serves four customer experiences: self-service returns and order changes, shopping lists with a model-built starter list, and a Pro account dashboard. The point is how it behaves when things go wrong: you can break any upstream service and watch the service level objective, the error budget, the circuit breakers and the alerts react.

**Live demo:** https://storefront-graphql-slo-lab-demo.tanglement.ai · synthetic orders, products and accounts.

## Try it in three minutes

1. **Returns desk.** Pick order ord-1001 and return a line; ord-1002 is outside the 30-day window; ord-1003 is still processing, so change a quantity. One query fans out to four services.
2. **List builder.** Describe a project ("build a deck and stain it"). A language model proposes a list, every SKU is checked against the catalog, and the label tells you whether the model or the keyword fallback answered.
3. **Pro dashboard.** Credit, quotes and recent orders, behind a feature flag.
4. **Reliability.** Send 30 requests, then run an experiment: stock service down (the desk stays up with stock shown as unknown), orders down (requests fail, the breaker opens, the fast-burn alert pages), catalog slow, returns policy flaky. Each run states what it expected and whether it got it.
5. **Rollouts.** Drag `genai_list_builder` from 0 to 100% and see which customers are in. Use the kill switch.

## Why it is built this way

- **Partial data beats a failed page.** Optional upstreams degrade a field to `null` and are named in `extensions.degraded`; critical upstreams fail the request; mutations fail closed, so a return or quantity change is never applied on an unverified answer.
- **Failure is bounded.** Each upstream has a 400 ms timeout and a circuit breaker (5 consecutive failures, then it sheds load for 8 calls).
- **Reliability is measured the way an on-call team would.** The SLO is 99% of requests good (succeeded within 500 ms). Alerts are burn-rate based: a fast-burn page over the last 20 requests and a slow-burn ticket over the window. Customer mistakes (an ineligible return, an unknown order) do not spend the budget.
- **Rollouts are stable.** A customer's bucket is a hash of flag and user, so raising a percentage only adds customers.
- **AI is bounded.** The model suggests; code validates every SKU and quantity. A malformed reply or a gateway failure falls back to rules and says so.

## Run it locally

```bash
cd projects/storefront-graphql-slo-lab
pip install -e ".[dev]"
PYTHONPATH=src flask --app "storefront_gql.app:create_app()" run --port 8080
pytest -q
ruff check src tests
```

## Technical details

- **Stack:** Python 3.11, Flask 3, graphql-core (schema-first SDL), gunicorn, plain JavaScript front end (no build step), `pytest`, `ruff`. Container: non-root, `$PORT`, `GET /health`, 128 MB guidance in `oracle.conf`. The structure maps directly onto a Java and Spring Boot service with a GraphQL gateway; the resilience and rollout logic is language-neutral.
- **Schema:** queries `returnsDesk`, `lists`, `proDashboard`; mutations `startReturn`, `modifyOrder`, `buildList`. Errors carry a code: `BAD_REQUEST` (client), `UPSTREAM_UNAVAILABLE` (server, counts against the budget).
- **Upstreams:** in-process simulations with a virtual latency clock (no sleeping), so fault experiments are instant and deterministic. Modes: ok, down, slow (+900 ms), flaky (50% 503).
- **SLO:** rolling window of 400 requests; fast burn threshold 14.4x over 20 requests, slow burn 3x over at least 50. Structured JSON log lines per request with a trace id.
- **Endpoints:** `POST /graphql`, `GET /api/state`, `POST /api/fault`, `POST /api/flag`, `POST /api/experiment`, `POST /api/traffic`, `POST /api/reset`.
- **Tests:** aggregation, degradation, breaker, timeouts, fail-closed mutations, rollout proportions, list builder validation and fallback, and each fault experiment against its stated expectation. The model caller is injected, so no test touches the network.
- **State:** in memory, one worker; reset from the Reliability tab.
