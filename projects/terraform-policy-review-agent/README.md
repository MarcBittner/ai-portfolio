# terraform-policy-review-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![review screen](docs/screenshot.png)

A reviewer for Terraform plans that span AWS and Azure. It reads a plan, checks it against policy rules, shows what each fix would touch, and lets a person approve or refuse it. A language model explains the risk in plain words; it never decides whether something is a problem.

**Live:** https://terraform-policy-review-agent.demo.tanglement.ai. All data is synthetic.

## Try it in three minutes

1. Press **Analyze the sample plan**. Twenty-three resources load and five problems appear, ranked by a computed priority. Each card gets a short model explanation with a label that says which model wrote it.
2. Open the **wildcard IAM policy** finding. You see the exact diff, the resources it touches (one), and a generated `terraform test` file for it.
3. Type a name and press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Try Apply before Approve: it is refused.
4. Open the **unencrypted database** finding. Turning on encryption forces Terraform to replace the database, which touches four resources. The limit is three, so approval is blocked.
5. Scroll to the refactor card: three copy-pasted log buckets become one module with `for_each`, with the `moved` blocks that keep state intact.
6. Open the **Eval** tab for per-rule precision and recall against hand-written answer keys. Or paste your own `terraform show -json` output on **Bring your plan**.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities, blast radius and patches are plain tested functions. The model only phrases the facts. Its reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- Nothing changes without a human. Fixes are proposals. Approve, apply and reject are separate steps, each written to a tamper-evident audit log.
- A fix is only offered if it checks out: the patched plan is re-run through the same rules, and the fix must clear its finding without creating a new one.
- The same review is available to other agents over MCP (`POST /mcp`). There is deliberately no approve tool.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/terraform-policy-review-agent
pip install -e ".[dev]"
uvicorn tfpolicy.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m tfpolicy.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** `terraform show -json` plans: `resource_changes` for the values and actions, `configuration.root_module.resources[].expressions` for references. References become a dependency graph. Deleted resources are not checked; replaced ones are.
- **Rules** (`policies.py`): `AWS-S3-001` public access block, `AWS-IAM-001` allow-all policy, `AWS-NET-001` SSH or RDP open to the internet (IPv4 or IPv6, port ranges included), `AZ-STG-001` public blob access, `AWS-RDS-001` unencrypted storage. Each rule is a check, a fix and metadata. Priority is severity weight plus 5 per dependent resource.
- **Blast radius.** An in-place change touches one resource. A change to an attribute listed in `FORCE_NEW` replaces the resource and touches it plus all transitive dependents. More than 3 is blocked.
- **Generated tests.** A `terraform test` run block per finding, and one for the module refactor. They are text; this demo does not run Terraform.
- **Composition.** Resources of one type that differ only by name and `Name` tag, three or more, are reported as a `for_each` module with `moved` blocks (`compose.py`).
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. The reply tier and label are shown in the UI. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Plan uploads are capped at 500 KB and 2,000 resources; the UI renders model text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three plans (main, clean, hold-out with deleted, replaced, unset and partially configured resources); per-rule precision, recall and F1; fix re-verification; blast-radius gating against the expected blocked set; refactor detection. Floors: F1 0.95, the rest 1.0. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** The IAM fix is a fixed least-privilege starting point, not inferred from usage. Terraform itself is not executed, so this reviews a plan; it does not replace `terraform validate` or a policy engine in CI.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
