# pr-tenant-onboarding-eks

One pull request puts a new customer on a shared Kubernetes platform on AWS: a namespace with a quota and access rules, an AWS role, secrets, mesh rules and an Argo CD application. Policy checks and isolation tests run first, and a change that fails them cannot merge.

**Live:** https://pr-tenant-onboarding-eks.demo.tanglement.ai. All data is synthetic and nothing touches a real cluster.

![A blocked pull request](docs/screenshot.png)

## Try it in three minutes

1. Keep **New customer, passes** and press **Open pull request**. The message becomes a short `tenant.yaml`. Every check passes. Press **Merge and deploy**.
2. Pick **Rushed request, blocked**. An oversized quota, a vulnerable image, plaintext traffic, full S3 access and a network open to every tenant are each caught, with the fix. Merge is disabled.
3. Press **Apply suggested fixes**. The file is corrected, the checks run again, and it can merge.
4. Edit the file yourself, for example point `secrets_path` at `tenants/*`, and press **Re-run checks**.
5. Press **Run the evaluation** to see each kind of bad change and whether the gate catches it.

## Why it is built this way

- **The customer team asks in plain words.** The platform team reviews one small file, not forty lines of YAML per customer.
- **The model reads and explains; code decides.** A value from the model is kept only if the request says it, and its review comment is dropped if it disagrees with the checks.
- **Isolation is tested, with controls.** Every "must not reach" test has a matching "must reach" test, so a tenant that is simply broken does not pass.
- **Failures come with a fix**, so a blocked request is a one-click correction instead of a ticket.

## Run it

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
uvicorn prtenant.api:app --app-dir src --port 8080
python -m prtenant.evaluate
```

## Technical details

- Python 3.11, FastAPI, one static page, no database.
- `spec.py` (request to `tenant.yaml`, strict validation), `checks.py` (policy checks, isolation probes, fixes), `manifests.py` (Namespace, ResourceQuota, RoleBinding, IRSA service account, NetworkPolicy, Istio PeerAuthentication and AuthorizationPolicy, ExternalSecret, Argo CD Application, Terraform for the IAM role), `review.py` (review comment).
- The checks are Python rules written the way Kyverno, Istio, IAM and external-secrets policies would behave. They do not run those tools, and the image scan results are made-up stand-ins for Syft and Grype output.
- The probes evaluate the tenant file against a model of the cluster. In a real pipeline they would run against a live namespace after sync.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible gateway. Without it a parser reads the request and a template writes the comment, and the page says so.
- The evaluation set is small and hand-written.
