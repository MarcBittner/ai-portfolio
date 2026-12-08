---
id: config-drift
title: Parameter changed outside Terraform
cause: config_drift
dimension: parameter
action: terraform_apply
---
## Symptoms
One host is slow while the same queries are healthy on its peer. The host's running parameters differ from the Terraform definition, and a change event from a console session precedes the slowdown. Plans for the slow queries are unchanged.

## Mitigation
Re-apply the Terraform module so the host returns to the reviewed value, then investigate why someone changed it by hand. Applying Terraform is a mutating action: propose it, review the plan and wait for approval.

## Verify
The parameter diff is empty, p95 returns to baseline and the console change is recorded in the incident notes. Restrict console parameter changes on production.
