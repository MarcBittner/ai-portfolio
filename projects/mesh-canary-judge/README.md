# mesh-canary-judge

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A progressive-delivery gate for a service that sits in the customer path behind an Istio service mesh. A new version is taking a slice of traffic through a VirtualService. This tool compares the canary subset with the stable subset over a ten-minute window of mesh telemetry, says **promote**, **hold** or **roll back**, writes the next traffic split as a VirtualService, prepares the rollback steps, and waits for a person to approve. A language model writes the change record. It never makes the call.

**Live:** https://mesh-canary-judge.demo.tanglement.ai. All metrics are synthetic and nothing touches a cluster.

## Try it in three minutes

1. Press **Clean release**. Every check passes and the verdict is promote. Open **2. Rollback runbook**: the VirtualService moves the canary subset from 25% to 50%.
2. Press **New serializer doubles CPU per request**. Errors and latency are fine, but each request costs more than twice the CPU, so at full traffic the autoscaler would run about twice the pods. Verdict: hold, fix before promoting. A rollback would be the wrong call.
3. Press **Chart change drops STRICT mTLS**. A Helm chart refactor left the canary accepting plaintext calls. Verdict: roll back, and it is a hard gate. The runbook rolls the chart back, re-applies STRICT PeerAuthentication and lists the plaintext callers. Open **3. Approval and audit**, choose *promote*, give any reason, and press Approve: it is refused.
4. Press **Peak traffic event hits both versions**. Both subsets are failing because a traffic peak is overflowing an upstream dependency. The judge sees that the stable version is just as sick and freezes promotion instead of blaming the new one.
5. Press **First 1% mesh step, too few samples**. The canary has 2% errors, but over 40 requests that proves nothing. Verdict: extend the window.
6. Press **Errors after a one-way schema change**. Verdict: roll back. Because the database change cannot be undone, the runbook says to ship a forward fix, not to roll the schema back. The timeline shows the problem was caught at minute 3 of 10.
7. Open **Eval** for the per-cause table (180 generated windows). Or paste your own window under **Bring your own window**.

## Why it is built this way

- Code decides, the model narrates. Every verdict comes from plain statistics and thresholds. The model only writes the change record, and its text is shown only if every number in it appears in the facts. Otherwise a template is shown and the label says so.
- Relative, not absolute. The canary is compared with the stable subset running at the same time, so a peak event or an upstream outage does not look like a bad release.
- Too little data is not a verdict. Rollback needs a minimum number of requests; below that the answer is "extend the window".
- Some gates cannot be argued with. A request reaching the canary without mTLS forces a rollback and cannot be overridden. Softer overrides need a written reason and are recorded.
- Cost is a release check. A version that needs twice the CPU per request will double the autoscaler's pods at peak, so it is held even when it is otherwise healthy.
- Rollback is a plan, not a button. The runbook depends on what changed: an image, a Helm chart, or a one-way migration.
- Nothing is applied without approval, and approve and apply are separate, hash-chained audit entries.

## Run it

```bash
cd projects/mesh-canary-judge
pip install -e ".[dev]"
uvicorn canary.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
python -m canary.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written change records.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. Sessions are in memory (200 at most). Container: non-root, read-only root filesystem, 192 MB (`oracle.conf`), `GET /health`.
- **Window:** ten per-minute rows for each subset, shaped like what `istio_requests_total` and the sidecar stats give you: requests, errors, p95 latency, upstream 503s (overflow and outlier ejection), CPU milliseconds, requests with `connection_security_policy="none"`, and sidecar retries.
- **Checks (`judge.py`):** two-proportion z-test with a minimum absolute difference for errors, 503s and retries; ratio thresholds for p95 (1.25x and 150 ms) and CPU per request (1.5x); plaintext is any new request without mTLS. Error-budget burn is the error rate over `1 - SLO` (99.5% here).
- **Decision order:** mTLS gate, then "stable burn at least 6x" (hold, not the canary's fault), then rollback for errors, latency or burn of at least 10x (only with 150 or more canary requests), then fewer than 600 requests (hold), then soft failures (hold), else promote.
- **Traffic split (`runbook.py`):** a `networking.istio.io/v1` VirtualService with `stable` and `canary` subsets: the next step of 1, 5, 25, 50, 100 on promote, unchanged on hold, canary weight 0 on rollback. Commands are written for Argo Rollouts with Istio traffic routing and Helm.
- **Time to detect:** the judge is re-run on prefixes of the window; the first prefix with a rollback verdict is the detection minute.
- **Eval (`eval-report.md`):** six causes times 30 seeds. The label comes from how each window is generated. Floors: rollback recall 1.0, false rollbacks 0, accuracy 0.95.
- **API:** `POST /api/judge`, `/api/note`, `/api/approve`, `/api/apply`, `GET /api/eval`. Body limit 40 KB, 20 change records per session.
- **Gateway:** `LLM_GATEWAY_URL` (shared llm-gateway). Replies are limited to 60 tokens and the label shows which tier answered. For an mTLS gap the computed finding must be quoted word for word, because small models tend to garble it.
