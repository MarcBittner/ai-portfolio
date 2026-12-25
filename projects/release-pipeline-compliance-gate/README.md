# release-pipeline-compliance-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

The release path of a team that ships healthcare software on AWS. Before a change merges, HIPAA, SOC 2 and ISO 27001 controls run as pipeline stages. After it merges, the Terraform is checked for drift, and the new version goes live in canary or blue-green steps and comes back by itself when it misbehaves.

**Live:** https://release-pipeline-compliance-gate.demo.tanglement.ai. All data is simulated and nothing touches an AWS account.

## Try it in three minutes

1. Press **Run pipeline gate** with every change ticked. The merge is blocked: an unencrypted database, a bucket that lost its public access block, a critical CVE in the lockfile, an unsigned image and an access key pasted by an AI-written patch. Each finding names the rule, the HIPAA, SOC 2 and ISO controls it maps to, the evidence line and the fix.
2. Untick everything and run again: release allowed. Tick only **no owner tag**: a warning, not a block.
3. Press **Run drift check**. Four console edits are found, with the plan line and the right fix: apply to revert, import into state, or write the value into the module.
4. Choose **Canary** and **Error spike appears at 25% traffic**, then **Run release**. It passes 5%, fails the gate at 25%, and traffic returns to the old version with no human step.
5. Choose **Blue-green** with the same release to see how many more users the same fault reaches.

## Why it is built this way

- Controls run inside the pipeline, not in a quarterly audit. A finding blocks the merge while the author still has the change open.
- Each rule is tied to the controls it evidences, so the same run produces the audit record.
- AI-written code goes through the same gates as everything else.
- Drift is a diff of reviewed state against live, with a decision per finding.
- The rollout gate compares the new version with the old one at the same time, and too little traffic is never a verdict.

## Run it

```bash
cd projects/release-pipeline-compliance-gate
pip install -e ".[dev]"
uvicorn pipegate.api:app --port 8040
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database, no model calls. Container: non-root, 128 MB, `GET /health`.
- **Gate (`gate.py`):** four stages (secret scan, IaC scan, dependency risk, signing). High and medium findings block; low findings warn; a finding can be waived by id. The page shows the GitHub Actions job that runs gitleaks, checkov, pip-audit and cosign before the deploy job.
- **Drift (`drift.py`, `estate.py`):** six resources in four Terraform modules, four injectable hand edits.
- **Rollout (`rollout.py`):** canary steps 5, 25, 50, 100 percent; pass needs at least 400 requests, error rate within 1.0 point and p95 within 1.25x of the old version. Argo Rollouts and ALB listener-weight definitions are shown.
- **API:** `GET /api/estate`, `POST /api/gate`, `POST /api/drift`, `POST /api/rollout`.
