---
id: terraform-drift
title: Infrastructure drift after a terraform apply
cause: infra_drift
dimension: infra_rev
action: revert_terraform
ratio_min: 2.5
explain_min: 0.5
---
## Symptoms
Latency rises only for deliveries handled on workers that carry a particular infra_rev, the terraform revision applied to the EKS node group, although every worker runs the same application build. An apply reached part of the fleet, for example a smaller instance type, a changed autoscaling limit or a security group rule.

## Mitigation
Run terraform plan against the last known good infra_rev, review the diff, and apply the revert. Applying infrastructure is a mutating action and needs approval. Never edit the node group by hand: that creates the next drift.

## Verify
All workers report the same infra_rev, the plan is clean, and p95 returns to baseline.
