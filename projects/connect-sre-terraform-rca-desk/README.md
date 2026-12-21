# connect-sre-terraform-rca-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

The people who run a contact center on AWS get three recurring jobs: decide whether a Terraform change to Amazon Connect is safe to apply, work out which change broke the call flow when answered contacts fall off a cliff, and prove that a disaster-recovery drill really met its recovery targets. This desk does all three on a synthetic estate, with plain deterministic checks you can read.

**Live:** https://connect-sre-terraform-rca-desk-demo.tanglement.ai · everything is made up; nothing calls AWS.

## Try this (about three minutes)

1. **Terraform plan review.** Pick "Rename the production Connect instance alias...". The plan replaces the Connect instance and phone number, turns off versioning on the recordings bucket and opens an agent port to the internet: verdict BLOCK, each finding with its reason, and the read-only AWS CLI commands (`aws connect describe-instance`, `aws s3api get-bucket-versioning`...) to attach as evidence. Pick "Add an overflow queue..." for a clean APPLY.
2. **Incident RCA.** Pick "Answered contacts fell to zero after a flow publish". Of four CloudTrail events, the desk names the Lambda reserved-concurrency change one minute before onset, not the earlier retention tweak, reports a 97% drop and 9 minutes to recover, and lists follow-ups (a pre-publish concurrency check, a baseline alarm). The second incident shows the opposite: an unrelated change in the window is not blamed and no incident is declared.
3. **Disaster-recovery drill.** The clean failover passes (RTO 41, RPO 10). The stale-replica drill misses both targets; the fast drill with no data validation fails anyway.

## Technical details

- Python 3.11, FastAPI, no database; fixtures in `src/desk/fixtures.py` follow the shapes of `terraform show -json`, CloudTrail and CloudWatch.
- `engine.review_plan`: rules for replacing stateful Connect resources, recordings versioning and KMS rotation, open ingress; one read-only CLI check per resource type.
- `engine.rca`: baseline from datapoints before onset, 20% materiality threshold, suspects are changes in the 15 minutes before onset.
- `engine.dr`: RTO and RPO are recomputed from timestamps; an unvalidated restore never passes.
- Tests: `pip install -e .[dev] && pytest`.
