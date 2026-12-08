# release-readiness-rollback-desk

![desk](docs/screenshot.png)

A new version of an AI agent service is waiting to ship. This desk answers three questions an engineering leader is accountable for:

1. **Is it ready?** Nine criteria, each with a named owner: tests, end-to-end run, model eval, capacity, alerts, runbook, support brief, security review and rollback plan. Anything open blocks the release and says whose move it is.
2. **Is it safe while it ships?** Traffic goes 10%, 50%, 100%. Error-budget burn on three objectives (requests succeed, answers start quickly, tasks come out right) stops it, and the fix is a revert in Git.
3. **What should the team fix next?** The last 12 releases, ranked by the cause that cost the most recovery time.

A language model reviews the rollback plan and drafts the customer update. It never decides whether to ship.

**Live:** https://release-readiness-rollback-desk.demo.tanglement.ai. The service, releases and telemetry are fictional; nothing touches a cluster.

## Try it in three minutes

1. **Clean release** is preloaded and reads GO. Press **Approve and start canary**: it is promoted.
2. Pick **Not ready**. NO-GO, three items open: the end-to-end run is from an older build, a new write permission was never reviewed, and the rollback plan says nothing useful. Shipping it is refused.
3. Press **Ask the model to review**, then **Insert a complete plan**. The plan item passes; the other two still block.
4. Pick **Agent answers get worse** and ship it. Errors and speed look fine, but task success burns its budget and the canary stops, with the one-line revert shown. Press **Draft the customer update**.
5. Pick **Three-minute blip**: the short window lights up, the long one does not, nothing is rolled back.
6. Pick **Customer-managed cluster**: the canary stops, but the revert waits until you record their change window.
7. Press **Read the last 12 releases**, then **Run the labelled checks**.

## Why it is built this way

- **Evidence is tied to the commit.** A passing end-to-end run of last week's build counts as no run.
- **Two windows before acting.** One short window rolls back on noise; one long window reacts too late.
- **The model can add doubt, never remove a block.** It must quote the plan's own sentence, and an invented quote is thrown away. A customer update that states a number it was not given is replaced by a plain template.
- **Where the cluster is not ours, nothing syncs by itself.**

## Technical details

- Python 3.11, FastAPI, one static page, no database. 192 MB container.
- `gate.py` readiness rules. Rollback-plan elements are pattern rules; they miss unusual phrasing, which costs a rewrite rather than a false pass. The labelled set in `evaluate.py` shows those misses.
- `burn.py` bad-event ratios per minute and the gate: burn rate of 6 or more over both 30 and 5 minutes stops the canary; 14.4 or more also pages. Windows are shorter than the usual 1 h and 6 h alerting pairs because a canary lasts an hour.
- `gitops.py` generates the Argo CD Application, Argo Rollouts Rollout and AnalysisTemplate, and PrometheusRule from the same thresholds. The manifests are illustrative and have not been applied to a cluster.
- `llm.py` calls the shared [llm-gateway](../llm-gateway) (`LLM_GATEWAY_URL`). The page shows which model tier answered; with no model available it says so and uses rules and a template.

```bash
pip install -e '.[dev]'
pytest -q
python -m readiness.evaluate
uvicorn readiness.api:app --port 8080
```
