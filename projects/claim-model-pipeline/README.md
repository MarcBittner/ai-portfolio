# claim-model-pipeline

A model that reads injury claim notes is about to change. This shows what has to happen before that change reaches production: the access it asks for is checked, its answers are scored field by field, it is rolled out in steps, and a second person signs it off.

Live: https://claim-model-pipeline.demo.tanglement.ai (all data is made up)

## Try it (about 3 minutes)

1. **Drug list cleanup** is already selected. Press **Run pipeline**. The eval blocks it: body part, surgery and attorney are unchanged, but opioid mentions are now being missed.
2. Press **Investigate**. The agent reads the release through tools and says why it stopped. The table shows which steps the model chose and which fell back to a fixed rule.
3. Choose **Quick fix for AccessDenied** and run it: the Terraform plan grants `bedrock:*` on everything and opens SSH to the internet. **Longer extraction prompt** passes the first two gates and is rolled back at 25% of traffic.
4. Choose **Wider surgery phrasing**, run it, and approve it. As `dana`, the author, you are refused. As `lee`, it is promoted. Both attempts are recorded.
5. Press **Read note** to have the live model read one note beside the rule extractor.

## Why it is built this way

- Code decides every gate. The model investigates and explains; it has no tool that can approve or deploy.
- Scores are per field with a recall floor on red flags, because one average hides the field that broke.
- A model reply that does not fit the expected shape, or states a number that is not in the evidence, is discarded, and the page says so.
- The page and the CI pipeline run the same gate code.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
python -m claimpipe.cli eval --release opioid-regression   # exits 1
uvicorn claimpipe.api:app --port 8080
```

## Technical details

| Part | Where |
|---|---|
| Gates (IAM and network scan, eval, canary) and the change record | `src/claimpipe/pipeline.py` |
| Synthetic notes and the extractor versions | `src/claimpipe/notes.py` |
| Releases, including Terraform plan JSON | `src/claimpipe/releases.py` |
| Read-only MCP server (`POST /mcp`, JSON-RPC 2.0, request/response only) | `src/claimpipe/mcp.py` |
| Agent loop and reply checks | `src/claimpipe/agent.py` |
| GitLab pipeline for this directory as a repository | `.gitlab-ci.yml` |
| Least-privilege Bedrock invoke policy module | `infra/terraform/bedrock.tf` |

- Thresholds: accuracy may drop at most 2 points per field; flag recall at least 95%; canary error rate at most 1 point above baseline and p95 at most 1.25x.
- The extractor versions under release are rule-based stand-ins, so the eval is reproducible to the digit and says nothing about how good any language model is.
- Canary measurements are fixed sample data, not live traffic.
- The model is reached through a shared gateway (`LLM_GATEWAY_URL`). The demo does not call AWS; the Terraform module and GitLab file are not applied or run by the demo.
- The change record is held in memory and resets on restart. Approver names are typed, not authenticated.
