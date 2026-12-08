# agent-deployment-pipeline

The gates between an AI prototype and production, shown on one working example. It reads a small repository that ships an agent app (an OpenTofu module, a GitHub Actions workflow, a JWT auth module and an agent runtime manifest), runs 24 checks in six gates, and proposes a patch for every failure. A person approves each patch; a blast-radius limit refuses a change that is too big to apply in one step.

**Live:** https://agent-pipeline.demo.tanglement.ai (a fictional repository; no real cloud account, identity provider or customer data is involved).

## Try this (about 3 minutes)

1. Open the page. The repository is already analysed: score 52 of 100, five failing checks, a pipeline bar with one box per gate and a Deploy box that says it is waiting.
2. Press **2. Open the top finding**. The JWT algorithm allowlist accepts HS256 as well as RS256. You get the exact diff, the file and line it came from, the plan counts, the blast radius, and a short pull-request text. The page says whether a model or the offline rules wrote that text.
3. Press **3. Try the oversized change**. Moving all three workspaces from a local module path to a pinned registry version would re-plan 33 resource instances. The limit is 12, so it is **blocked**: it cannot be approved. The page offers a smaller slice (dev only, 11) that fits.
4. Press **4. Approve and apply a fix**. A named approver approves, apply runs as a simulation, the checks re-run on the patched files, and the audit log gets an entry with the diff hash and the score before and after (52 to 64). Apply without approval is refused by the server, not only greyed out in the page.
5. Press **5. Token gate**, then apply the JWT fix and press it again. A token signed with HS256 is accepted by the unfixed auth module and rejected after the fix. The verdict is computed from the repository's own `auth.py`.
6. Press **6. Show the eval**: 26 repositories, 48 seeded defects, precision and recall per check, and a regression gate.

Apply all five fixes (the oversized one in three dev, staging, prod slices) and the Deploy box turns to "ready for approval" at 100.

## Why it is built this way

- **The code decides; the model phrases.** Findings, numbers, patches, blast radius and the approval state come from deterministic code. A model also words the one-line summary and the pull-request text. That wording is shown beside the computed sentence, labelled with the model that wrote it, and only if it states the computed score or blast radius and the check id; otherwise the page says it was rejected.
- **Nothing is applied without a person.** Propose, approve, apply are three server-side states. A blocked proposal cannot be approved; a proposal made against an older version of the repository cannot be applied.
- **A fix is proven by re-checking the patched files**, not by trusting the patch. The eval applies every proposed patch and requires the finding to disappear without a new one appearing.
- **Every finding points at a file and line**, and a few checks look across files (the model named in the agent manifest must be the model the production role is allowed to call).
- **Honest limits.** The checks are a block scanner and regexes over a small subset of OpenTofu, GitHub Actions YAML and Python, not a replacement for Checkov, tfsec or OPA. The agent manifest is a simplified stand-in, not a real runtime schema. The token gate checks claims only; signatures would be checked against the identity provider's key set in the running app. The eval measures the rules against defects seeded into synthetic repositories, not against a real one.

## Run locally

```bash
cd projects/agent-deployment-pipeline
./run.sh setup
./run.sh demo      # the two repositories in the terminal
./run.sh serve     # http://127.0.0.1:8040
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic, PyYAML; one static page, no build step; state is in memory per browser session (capped), no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB (`oracle.conf`).
- `files.py`: the synthetic repository (module `main.tf` with 11 resources and `variables.tf`, three workspace files, one workflow, `auth.py`, `agent.yaml`, runbook, changelog). `hcl.py`: a brace-matching block scanner and attribute reader.
- `checks.py`: 24 checks, each a rule, a patch function and a mutation that seeds the defect. Gates: template (3), module (8), CI (6), auth (3), runtime (3), monitoring (1). Severity weights 12, 6 and 3 points off 100. Cover OIDC with no static keys, least-privilege token, actions pinned to commit SHAs, image signing, a policy scan before apply, an approval-gated apply job, S3 and KMS settings, ECR immutability and scanning, IAM wildcards, module version pinning, JWT algorithm, audience and issuer, image digest, guardrail, alarms.
- `plan.py`: unified diff; plan counts by comparing resource blocks; blast radius = resource instances touched across the workspaces that consume the module (module edits reach all three; a source or version change re-plans all 11 resources in each workspace; a forced replacement counts triple); limit 12; smallest workspace slice that fits; propose, approve, apply with a stale-base check and an audit entry (sha256 of the diff).
- `jwtgate.py`: five fixed sample tokens, evaluated against the algorithm allowlist, audience and issuer checks, expiry and leeway read from the repository's `auth.py`; a fixed clock keeps it reproducible.
- `evaluate.py`: the two preloaded repositories plus 24 variants made by injecting 1 to 3 defects (every check is injected at least once; fixed seed, identical report every run). Labels are the injected defects. Reports precision and recall per check, the share of patches that clear their finding without adding another, and whether the blast gate blocks exactly the change designed to be oversized. Gate: overall precision and recall at least 0.95, each check at least 0.9, patches and blast gate 1.0.
- `llm.py`: shared gateway client (`LLM_GATEWAY_URL`); offline when unset or on any error; the UI shows which tier answered. Short prompts (60 tokens) so the CPU fallback model answers quickly; identical guided inputs are served from the gateway cache.
- Tests: `tests/` (every check against its mutation and fix, blast numbers, approval and stale-proposal rules, API flow and session isolation, token verdict before and after the fix, model-output handling, eval reproducibility and a broken-rule failure case). CI: `projects-ci`.
