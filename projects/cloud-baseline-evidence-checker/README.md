# cloud-baseline-evidence-checker

A cloud security baseline that runs on a Terraform plan and writes its own evidence. Put a plan in; get the failed controls on AWS and Google Cloud, and one evidence record for every check, before anything is applied.

**Live:** https://cloud-baseline-evidence-checker.demo.tanglement.ai. All data is synthetic.

## Try it in three minutes

1. Press **Check the sample plan**. It describes an engineering compute platform: a cluster login node, a license server, buckets, a database, a notebook firewall. Eleven checks fail, and two resources are listed as not assessed because no control covers them yet.
2. Press **Explain** on a finding. A model rewrites it for the engineer who owns the resource, with a label saying which tier answered.
3. Press **Accept risk** on one. Without a named owner, a reason and an expiry within 90 days it is refused. An accepted finding shows as an exception, never as a pass.
4. Press **Check the remediated plan**. The findings close. A resource that simply disappears from a plan is reported as gone, not as fixed.
5. Under **Evidence records**, press **Verify chain**, then **Edit a record, then verify**. The edit is caught at the exact record.

## Why it is built this way

- Code decides, the model explains. Every verdict is a small tested function. The model's reply is shown only if it states no number that is missing from the facts.
- Evidence is a by-product of the check, not a separate chore. Passes are recorded as well as failures.
- Coverage gaps are shown. A resource no control looks at is not a passing resource.
- Recurring findings point at one systemic fix (a module default, an organization policy) instead of repeated manual repair.
- Small on purpose: no database, no agent framework, one page. Another engineer can read all of it in a sitting.

## Run it

```bash
cd projects/cloud-baseline-evidence-checker
pip install -e ".[dev]"
uvicorn baseline_evidence.api:app --port 8080    # open http://127.0.0.1:8080
pytest -q && ruff check src tests
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway for model-written explanations; without it a template is shown.

## Technical details

- **Input** (`plan.py`): the JSON from `terraform show -json`. Resources being deleted are skipped.
- **Controls** (`controls.py`): twelve controls over IAM, network exposure, embedded credentials, instance metadata, public storage, backup retention, certificate renewal, audit trail and cost ownership tags. Each names a NIST 800-53 control it supports; the mapping is a reading aid, not an audit opinion.
- **Evidence** (`evidence.py`): each record holds the control, resource, expected and observed values, the plan's SHA-256, the time and the previous record's hash. A record about an embedded secret stores the field name only. The chain shows that a record was edited; it is not a signature, so a real deployment would store the head hash somewhere the editor cannot write.
- **State**: none on the server. Exceptions and the previous run live in the browser tab.
- **API**: `GET /api/controls`, `GET /api/sample/{before|after}`, `POST /api/check`, `POST /api/verify`, `POST /api/explain`, `GET /health`.
- **Limits**: it reads a plan, not a live account, so console changes are invisible to it. A production version would run these as OPA or Conftest rules in CI and add AWS Config and Security Command Center findings.
