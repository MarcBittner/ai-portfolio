# terraform-compliance-rollout-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

One pipeline for an AWS platform team: keep the estate in modular Terraform with no drift, run HIPAA, SOC 2 and ISO 27001 checks on every change, and let a change go live only through a canary or blue-green rollout that rolls back by itself.

Everything is simulated: the checks parse the real Terraform files in `infra/` and compare them with a simulated live estate. Nothing touches an AWS account.

## Try it in three minutes

1. Press **Run drift and compliance pipeline**. The Terraform in `infra/` is parsed at request time: five modules, 18 resources. Five hand edits are found: SSH opened to the whole internet, database backups cut from 14 days to 1, a node group scaled in the console, load balancer access logs switched off, and a bucket nobody put in code. The compliance scan maps each one to HIPAA, SOC 2 and ISO 27001 controls, and the policy gate blocks the deploy.
2. Press **Apply** on each finding. A revert is `terraform apply`; the node count is codified in the module through a reviewed change; the orphan bucket is imported into Terraform with its public access block, versioning and KMS encryption. Each step shows the Terraform change. When the list is empty the gate turns green.
3. Choose **Canary** and **Error spike appears at 25% traffic**, then **Run release**. The release passes 5%, fails the gate at 25%, and traffic returns to the blue version with no human step.
4. Choose **Blue-green** with the same release: all traffic flips at once, so the same fault reaches everyone before it is caught and rolled back. The Terraform listener-rule weights that do the flip are shown.
5. Press **Reset to all hand edits** and **Run release**: the CI/CD gate refuses to deploy while findings are open. **Errors after a one-way database migration** shows a runbook that ships a forward fix instead of reversing the schema. **Small error increase, too little traffic** shows a gate that refuses to guess on a small sample.

## Why it is built this way

- The demo reads the actual `.tf` files on every request. The drift check and the compliance controls run on the reviewed configuration itself, not on a copy of it, so a change to a module changes the verdict.
- Drift is a diff of reviewed code against live, with a decision per finding. A change worth keeping is written into the module; a change that is a mistake is reverted by apply; an unknown resource is imported.
- The compliance gate cites the control it relates to rather than claiming an audit. High findings and any drift block the deploy; code signing and GitOps sync are skipped until the gate is green.
- The rollout gate compares the new version with the old one at the same time, so a traffic surge does not look like a bad release. Too little traffic is never a verdict. Rollback is a weight change, not a rebuild.
- The pipeline template in `pipelines/ci.yml` and the Argo Rollouts manifest in `infra/argo/` show the same steps as real CI/CD files.

## Run it

```bash
cd projects/terraform-compliance-rollout-desk
pip install -e ".[dev]"
uvicorn tfdesk.api:app --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database, no model calls. Container: non-root, 128 MB (`oracle.conf`), `GET /health`.
- **Terraform (`infra/`):** five modules (network, data, cluster, iam, delivery) and a root module with S3-backed state, parsed by `src/tfdesk/hclread.py` (a small HCL reader for the subset used here: blocks, nested blocks, lists, objects, heredocs, variable references). 18 resources are normalised into comparable state attributes in `estate.py`; five injectable hand edits stand in for live drift.
- **Drift (`drift.py`):** compares reviewed attributes with live, finds unmanaged resources, sorts by severity, emits a `terraform plan`-style line per finding and an action: apply, codify or import.
- **Compliance (`compliance.py`):** 14 rules over the effective estate covering network exposure, RDS encryption/public access/backups/deletion protection, S3 public access block/versioning/KMS encryption, KMS rotation, EKS endpoint and audit logs, IAM wildcards, load balancer access logs, VPC flow logs and log retention. Each finding cites HIPAA (45 CFR 164), SOC 2 and ISO 27001 clause references. This is a pointer, not a compliance attestation.
- **Pipeline (`pipeline.py`):** six stages from `terraform fmt -check` to cosign signing and Argo CD sync; `POST /api/fix` applies a safe remediation and re-runs the gate.
- **Rollout (`rollout.py`):** canary steps 5, 25, 50, 100 percent; blue-green deploys green with smoke checks, then flips 100 percent. Pass needs at least 400 requests, error rate within 1.0 point of the old version and p95 within 1.25x. Windows are seeded, so every run gives the same numbers. The manifests come from `infra/argo/rollout-canary.yaml` and the Terraform listener rule.
- **API:** `GET /api/estate`, `POST /api/pipeline`, `POST /api/fix`, `POST /api/release`.
