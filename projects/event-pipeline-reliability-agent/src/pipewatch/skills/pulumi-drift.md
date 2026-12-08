---
id: pulumi-drift
title: Infrastructure drift from the reviewed Pulumi program
cause: infra_drift
dimension: infra_rev
action: pulumi_reconcile
ratio_min: 2.5
explain_min: 0.5
reversible: yes
---
## Symptoms
Latency rises on part of a stage and no application release went out. The slow batches share one infra_rev, the stack revision the worker group was last changed to, and the other workers still run the reviewed one. Typical cause: an out-of-band console change, a partial apply or a resized autoscaling group.

## Mitigation
Run a refresh to show the drift, read the diff against the reviewed program, then apply the program to restore it. Prefer a code change over a console edit. Applying infrastructure is a mutating action and needs approval after a reviewed preview.

## Verify
The refresh shows no remaining diff, the slow batches stop appearing and p95 returns to baseline. Add a drift check to CI so the next out-of-band change opens a ticket.
