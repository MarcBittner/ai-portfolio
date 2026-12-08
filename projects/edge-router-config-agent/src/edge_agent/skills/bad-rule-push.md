---
id: bad-rule-push
title: Bad routing rule push
cause: bad_rule_push
dimension: rule_version
action: rollback_rules
ratio_min: 3.0
explain_min: 0.6
---
## Symptoms
5xx responses (502, 503) rise on one service right after a routing-rule push. The failing requests all carry one rule_version, a partial rollout of the rule set to the edge fleet, while requests still on the previous rule_version are healthy. No POP, upstream pool or customer explains the errors.

## Mitigation
Pin the rule set back to the previous rule_version on every POP. Pinning is a mutating action: propose it, replay it against the recorded traffic, wait for an on-call engineer to approve and record who approved it. Do not roll forward during the incident.

## Verify
Error rate on the service returns to baseline within one window and no request carries the bad rule_version. Open a follow-up to add the failing case to the rule-set validation.
