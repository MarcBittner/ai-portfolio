# aws-drift-canary-rollback-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Two checks an infrastructure team on AWS runs every day. Does what is running still match the reviewed Terraform? Can a new version go live in blue-green or canary steps, and come back by itself when it misbehaves?

**Live:** https://aws-drift-canary-rollback-desk.demo.tanglement.ai. All data is simulated and nothing touches an AWS account.

## Try it in three minutes

1. Press **Run drift check**. Four hand edits are found: SSH opened to the whole internet, database backups cut from 14 days to 1, a node group scaled in the console, and a bucket nobody put in code. Each comes with the plan line and the right fix: apply to revert, import into state, or write the new value into the module.
2. Untick the boxes and run again. The plan is clean.
3. Choose **Canary** and **Error spike appears at 25% traffic**, then **Run release**. The release passes 5%, fails the gate at 25%, and traffic returns to the old version with no human step. The page shows how many users saw the bad version.
4. Choose **Blue-green** with the same release. All traffic flips at once, so the same fault reaches everyone before it is caught. The Terraform listener-rule weights that do the flip and the rollback are shown.
5. Try **Errors after a one-way database migration**: the runbook says to ship a forward fix, not to reverse the schema. **Small error increase, too little traffic** shows a gate that refuses to guess on a small sample.

## Why it is built this way

- Drift is a diff of reviewed state against live, with a decision per finding. A change worth keeping is written into the module; a change that is a mistake is reverted by apply; an unknown resource is imported.
- The rollout gate compares the new version with the old one at the same time, so a traffic surge does not look like a bad release.
- Too little traffic is never a verdict. The canary keeps stepping and the page says so.
- Rollback is a weight change, not a rebuild. The old version stays up until the new one has passed.

## Run it

```bash
cd projects/aws-drift-canary-rollback-desk
pip install -e ".[dev]"
uvicorn rollwatch.api:app --port 8040
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database, no model calls. Container: non-root, read-only root filesystem, 160 MB (`oracle.conf`), `GET /health`.
- **Estate:** six resources in four Terraform modules (network, data, cluster, IAM); four injectable hand edits in `estate.py`. `drift.check` diffs state attributes against live, finds resources missing from state, and sorts by severity.
- **Gate (`rollout.py`):** canary steps 5, 25, 50, 100 percent; blue-green deploys green with smoke checks, then flips 100 percent. Pass needs at least 400 requests, error rate within 1.0 point of the old version and p95 within 1.25x. Windows are seeded, so every run gives the same numbers.
- **Definitions shown:** an Argo Rollouts canary with analysis template and delayed scale-down, and a Terraform ALB listener rule with blue and green weights.
- **API:** `GET /api/estate`, `POST /api/drift`, `POST /api/rollout`.
