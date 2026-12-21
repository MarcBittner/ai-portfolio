# multi-tenant-model-serving-desk

A small model-serving platform in one page. Teams from different tenants call a versioned prediction API, send batches of samples through a job queue, and see results, errors and usage in a React screen. The model is a deliberately tiny synthetic solubility model (made-up coefficients, not chemistry): the point is the serving layer around a model, not the model.

**Live:** https://multi-tenant-model-serving-desk-demo.tanglement.ai (synthetic data only, state resets when the container restarts).

## Try this (about 3 minutes)

1. Open the page. Tenant **tenant-alpha** is selected. Press **Predict (v2)**: the answer carries a confidence interval and a model version. Press **Predict (v1)**: the old contract returns only `logS` and the response carries a `Deprecation` header pointing at v2.
2. Set **logP** to 99 and predict: the request is refused (HTTP 422) and names the field. Nothing is charged to your usage.
3. Press **Run sample batch (29 rows)**. Watch the progress bar. Two rows time out twice and succeed on the third attempt (retries column), two rows hit a backend outage and fail, one row is rejected by the model for good. The job ends **partial**: 26 rows are served, 3 are listed with their errors.
4. Press **Retry failed rows**. Only the 3 failed rows run again. The two outage rows now succeed; the rejected row fails again and stays listed. Nothing that already succeeded is recomputed.
5. Switch to **tenant-beta** and press **Try tenant-alpha's last job**: HTTP 404, as if the job did not exist. Beta's usage is separate, and its quota (50 rows) is smaller: run the sample batch twice and the second submit is refused with HTTP 429.

## Why it is built this way

Callers write code against a contract, so each version has its own request and response shape and the old one keeps working, marked deprecated, while callers move. Every input is validated before it reaches the model, so bad data is a clear 422 and never a model error. Batch work is accepted at once (202) and processed by a bounded worker pool; each row retries on transient faults with backoff, a permanent fault is not retried, and one bad row never fails the batch. A tenant can only see its own jobs and usage, and an unknown job and another tenant's job look the same. An `Idempotency-Key` makes a repeated submit return the same job without charging twice.

## Run locally

```bash
cd projects/multi-tenant-model-serving-desk
pip install -e ".[dev]"
(cd web && npm install && npx vite build && cp -r dist ../src/modelserve/static)
uvicorn modelserve.api:app --port 8080
pytest -q
```

Demo keys: `demo-key-alpha`, `demo-key-beta` (header `X-API-Key`).

## Technical details

- **Stack:** Python 3.11, FastAPI, Pydantic v2; React 18 (Vite) front end; one Docker image (node build stage, python runtime, non-root). Kubernetes manifests for an EKS-style deployment are in `deploy/k8s/` (deployment with probes and resource limits, service, autoscaler); the live demo runs the same image as a single container.
- **Contracts:** `POST /v1/predict` (flat descriptors in, `{logS}` out, `Deprecation` and `Link: rel=successor-version` headers); `POST /v2/predict` (`sample_id` plus `descriptors` in; value, class, 95% interval, model version out). Unknown fields are rejected (`extra="forbid"`), numeric ranges are enforced by Pydantic.
- **Auth and isolation:** `X-API-Key` maps to a tenant. Jobs are stored per tenant and every read goes through a tenant check; a foreign job id returns 404. Production would use OIDC and a database with row-level tenant keys; the demo keeps state in memory.
- **Usage:** per tenant requests, rows, errors and rows per model version; a row quota returns 429 before any work starts.
- **Jobs** (`jobs.py`): `POST /v2/jobs` returns 202 with `Location`; `GET /v2/jobs/{id}` reports state, done/failed/pending counts and per-row attempts and errors; `POST /v2/jobs/{id}/retry-failed` re-queues failed rows only. 4 concurrent rows, 3 attempts, exponential backoff. Fault injection is keyed on the sample id suffix (`-flaky`, `-outage`, `-poison`) so the failure paths are reproducible.
- **Tests:** auth, contract differences, validation, usage and quota, partial failure and recovery, tenant isolation, idempotency.
