---
id: provider-maintenance
title: Ad platform maintenance window
cause: provider_maintenance
dimension: source
action: backfill_after_window
ratio_min: 3.0
explain_min: 0.5
---
## Symptoms
Ingest failures and timeouts are concentrated on one source, an ad platform API, while every other source is healthy and nothing was deployed. The failing calls time out at the client limit.

## Mitigation
Do not restart or scale anything: the fault is not ours. Silence the source's alerts for the announced window, then replay the missed batches when the provider answers again so attribution has no gap. Both steps are proposed and wait for approval.

## Verify
After the window, the source's failure rate returns to baseline and the replay has filled the gap. Record the window so the next one is silenced in advance.
