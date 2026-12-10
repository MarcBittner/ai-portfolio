# tenant-onboarding-isolation-proof

One pipeline run puts a new tenant on a shared Google Cloud / GKE platform, then proves it cannot reach its neighbours. The test results are the evidence an assessor reads.

**Live:** https://tenant-onboarding-isolation-proof.demo.tanglement.ai. Synthetic tenants; nothing touches a real cloud.

![The pipeline run](docs/screenshot.png)

## Try it in three minutes

1. Keep **New tenant, passes** and press **Run the pipeline**. Five isolation tests pass: identity, network, data, logs and compute.
2. Press **Approve and apply**, then **Offboard tenant**. Every binding is removed, the key is scheduled for destruction and the audit logs are kept.
3. Under **Sneak a bad change into this run**, pick one, for example *Delete a neighbour's default-deny network policy*, and run again. The matching test fails, names the leak, and approval is refused.
4. Pick **Risky ask, blocked**. Owner access, a public bucket, a shared key and skipped tests are all refused.
5. Press **Draft the decision record**, then open the generated Terraform and Kubernetes files.

## Why it is built this way

- Isolation is tested on every change, so the evidence is never older than the platform.
- Every "cannot" test has a matching "can" test. A platform that denies everything fails too.
- Code decides. A model reads the request and writes the rationale paragraph; a value or number it makes up is dropped.
- Nothing is applied without a person approving it.
- Evidence entries are hash-chained, so an edited result is detectable.

## Run it

```bash
pip install -e .[dev]
uvicorn tenantproof.api:app --port 8080
pytest -q
python -m tenantproof.evaluate
```

## Technical details

- Python 3.11, FastAPI, one static page. In memory, no database.
- `platform.py` is a model of the platform (project in an Assured Workloads folder, IAM bindings, Workload Identity, Shared VPC and service perimeter, customer-managed key, network policy, pod security, Binary Authorization, quota, log view). The probes in `isolation.py` evaluate that model; they do not call Google Cloud.
- `render.py` writes illustrative Terraform and Kubernetes YAML from the validated spec. It is not applied. In a real pipeline the same five probes would run against the live project after `terraform apply`.
- NIST 800-53 control ids on each test show where the evidence would be filed. This is not an authorization package.
- `LLM_GATEWAY_URL` switches the model on; without it the parser and a fixed template do the work.
