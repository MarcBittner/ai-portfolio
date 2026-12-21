# regulated-release-pipeline-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

How a change reaches production in a healthcare-regulated AWS estate, in three steps. Do security and compliance checks run inside the pipeline and stop a bad change? Does what is running still match the reviewed Terraform? Can the new version go live in blue-green or canary steps, and come back by itself when it misbehaves?

**Live:** https://regulated-release-pipeline-desk-demo.tanglement.dev. All data is simulated and nothing touches an AWS account.

## Try it in three minutes

1. Choose **Terraform makes the patient database public and unencrypted** and press **Run pipeline**. The change is blocked before any environment is touched. The page names the HIPAA, SOC 2 and ISO controls it breaks and the one-line fix. Choose **Clean change** and all six checks pass.
2. Try **AI-written change with a hard-coded token and no human review**: AI-generated code goes through the same gates as everything else.
3. Press **Run drift check**: four hand edits are found, each with the plan line and the right fix (apply to revert, import into state, or write into the module).
4. Choose **Canary** and **Error spike appears at 25% traffic**, then **Run release**: it fails the gate at 25% and traffic returns to the old version with no human step. Compare with **Blue-green**, where the same fault reaches everyone first.

## Why it is built this way

- Checks live in the pipeline, not in a quarterly review. A failing check blocks the deploy job, and the results, bill of materials and signature are kept with the build as audit evidence.
- Each check is tied to the controls it supports, so an auditor and an engineer read the same result.
- Drift is a diff of reviewed state against live, with a decision per finding.
- The rollout gate compares the new version with the old one at the same time; too little traffic is never a verdict.
- Rollback is a weight change, not a rebuild.

## Run it

```bash
cd projects/regulated-release-pipeline-desk
pip install -e ".[dev]"
uvicorn releasegate.api:app --port 8040
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database, no model calls. Container: non-root, 160 MB (`oracle.conf`), `GET /health`.
- **Pipeline (`compliance.py`):** secret scan, dependency risk, Terraform policy scan, SBOM, image signing and verification, human review. Six scenarios; each failing stage lists mapped controls and a fix. The shown GitHub Actions job gates `deploy` on `gate`.
- **Estate:** six resources in four Terraform modules; four injectable hand edits in `estate.py`. `drift.check` diffs state against live and finds resources missing from state.
- **Gate (`rollout.py`):** canary steps 5, 25, 50, 100 percent; blue-green flips after smoke checks. Pass needs at least 400 requests, error rate within 1.0 point of the old version and p95 within 1.25x. Windows are seeded.
- **API:** `GET /api/estate`, `POST /api/pipeline`, `POST /api/drift`, `POST /api/rollout`.
