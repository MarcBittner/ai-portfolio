# Eval report

12 labelled scenarios. Cause exact match 100%, verdict 100%, ready/blocked 100%. Gate (verdict and ready 100%, cause >= 90%): PASS.

| scenario | expected causes | got | verdict | ready |
|---|---|---|---|---|
| clean cloud customer | - | - | proceed ok | ready ok |
| data-centre DNS gap | dns_unresolvable | dns_unresolvable | proceed_after_fix ok | blocked ok |
| shared kiosks and multicast | agentless_clients, protocol_unsupported | agentless_clients, protocol_unsupported | disqualify_early ok | blocked ok |
| firewall drops cluster API | port_blocked | port_blocked | proceed_after_fix ok | blocked ok |
| CI service down | service_not_listening | service_not_listening | proceed_after_fix ok | blocked ok |
| IdP group renamed | idp_group_mismatch | idp_group_mismatch | proceed_after_fix ok | blocked ok |
| unlisted users in use | access_drift | access_drift | proceed_after_fix ok | blocked ok |
| no posture signal for platform | posture_signal_missing | posture_signal_missing | proceed_after_fix ok | blocked ok |
| DNS gap after the fix | - | - | proceed ok | ready ok |
| one agentless device | agentless_clients | agentless_clients | disqualify_early ok | blocked ok |
| multicast resource added | protocol_unsupported | protocol_unsupported | disqualify_early ok | blocked ok |
| DNS fixed, then firewall | port_blocked | port_blocked | proceed_after_fix ok | blocked ok |

| cause | tp | fp | fn | precision | recall |
|---|---|---|---|---|---|
| access_drift | 1 | 0 | 0 | 1.00 | 1.00 |
| agentless_clients | 2 | 0 | 0 | 1.00 | 1.00 |
| dns_unresolvable | 1 | 0 | 0 | 1.00 | 1.00 |
| idp_group_mismatch | 1 | 0 | 0 | 1.00 | 1.00 |
| port_blocked | 2 | 0 | 0 | 1.00 | 1.00 |
| posture_signal_missing | 1 | 0 | 0 | 1.00 | 1.00 |
| protocol_unsupported | 2 | 0 | 0 | 1.00 | 1.00 |
| service_not_listening | 1 | 0 | 0 | 1.00 | 1.00 |
