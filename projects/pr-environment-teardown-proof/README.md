# pr-environment-teardown-proof

A platform that serves many clients needs each client's environment to appear the same way every time, stay apart from the others, and disappear completely when the work ends. Here, merging one pull request creates the environment and deleting its file destroys it. Gates block a bad change before anything exists, and teardown is proven by looking at the cloud account, not by trusting that the destroy command said success.

**Live:** https://pr-environment-teardown-proof.demo.tanglement.ai. The clients are synthetic and no cloud account is touched.

![Teardown reported success but three things were left behind](docs/screenshot.png)

## Try it in three minutes

1. The page opens on a pull request for a new client environment. All ten gates pass. Press **Merge**.
2. Read the isolation tests (it can reach its own data and not its neighbour's), the resources it created, and the monthly cost attributed to that client, including model spend.
3. Press **Delete the environment file**. Destroy reports success, but the proof fails: a volume, a snapshot and a log group are still there.
4. Press **Remove them and prove it again**. The proof passes and prints a receipt.
5. Open **Pull request from a coding agent**. Five gates block it: a stored key, open outbound traffic, an unsigned image, an incomplete bill of materials and credentials that last too long. Press **Apply the fixes**.
6. Type a request in plain words and press **Draft the environment file**.

## Why it is built this way

- One file per client. The pull request is the request, the review and the audit record.
- Gates are small functions with one reason and one fix each, so adding one is easy and a false positive is easy to find and remove.
- A successful destroy is not proof. Clusters and providers create things the infrastructure state never lists, so the check scans the account by tag and by name.
- Every "cannot reach" test has a matching "can reach" test.
- Code decides, the model drafts and words. It cannot move a client's data to another region, and a review comment that approves a blocked change is thrown away.

## Run it

```bash
cd projects/pr-environment-teardown-proof
pip install -e ".[dev]"
uvicorn prenv.api:app --port 8080      # open http://127.0.0.1:8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model. Without it, built-in rules do both jobs and the page says so.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory, one simulated account per browser session.
- `spec.py`: the environment file, its validation, the smallest fix that passes, and an illustrative cost estimate.
- `gates.py`: a registry of ten gates (identity, network, supply chain, AI governance, data residency, cost). Any failure blocks the merge.
- `cloud.py`: apply from pinned module versions, isolation probes, teardown in reverse dependency order, the account scan, and a hash-chained audit trail.
- `llm.py`: request drafting and review comment through the gateway, each with a rule-based fallback.
- The cloud is a model. A real build would run Terraform or OpenTofu on merge, use the provider's tagging API and resource listing for the scan, and enforce the same rules with an admission controller.
