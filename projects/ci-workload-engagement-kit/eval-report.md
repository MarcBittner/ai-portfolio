# Eval report

14 labelled scenarios. Cause exact match 100%, verdict 100%, ready/blocked 100%. Gap detection per customer: all match. Ask routing 100% of 10. Gate (verdict and ready 100%, cause >= 90%, gaps match, asks >= 90%): PASS.

| scenario | expected causes | got | verdict | ready |
|---|---|---|---|---|
| clean customer | - | - | proceed ok | ready ok |
| image builds on a queue without a container runtime | tool_missing_on_queue | tool_missing_on_queue | proceed_after_fix ok | blocked ok |
| no gap in the history | - | - | decline ok | blocked ok |
| secret not exposed on the queue | env_secret_missing | env_secret_missing | proceed_after_fix ok | blocked ok |
| test reports no longer collected | artifact_path_mismatch | artifact_path_mismatch | proceed_after_fix ok | blocked ok |
| carried-over timeout of 4 minutes | timeout_below_p95 | timeout_below_p95 | proceed_after_fix ok | blocked ok |
| step points at a queue that does not exist | queue_unknown | queue_unknown | proceed_after_fix ok | blocked ok |
| history exported before the pool was resized | history_stale | history_stale | proceed_after_fix ok | blocked ok |
| account quota of 8 agents | quota_ceiling | quota_ceiling | proceed_after_fix ok | blocked ok |
| budget cap at 15% of today | - | - | decline ok | blocked ok |
| runtime added, then clean | - | - | proceed ok | ready ok |
| runtime added, secret missing | env_secret_missing | env_secret_missing | proceed_after_fix ok | blocked ok |
| two faults: runtime and a typo | queue_unknown, tool_missing_on_queue | queue_unknown, tool_missing_on_queue | proceed_after_fix ok | blocked ok |
| runtime added, test queue loses postgres | tool_missing_on_queue | tool_missing_on_queue | proceed_after_fix ok | blocked ok |

| cause | tp | fp | fn | precision | recall |
|---|---|---|---|---|---|
| artifact_path_mismatch | 1 | 0 | 0 | 1.00 | 1.00 |
| env_secret_missing | 2 | 0 | 0 | 1.00 | 1.00 |
| history_stale | 1 | 0 | 0 | 1.00 | 1.00 |
| queue_unknown | 2 | 0 | 0 | 1.00 | 1.00 |
| quota_ceiling | 1 | 0 | 0 | 1.00 | 1.00 |
| timeout_below_p95 | 1 | 0 | 0 | 1.00 | 1.00 |
| tool_missing_on_queue | 3 | 0 | 0 | 1.00 | 1.00 |

| gap detection | expected | got |
|---|---|---|
| orchard | idle_pool, queue_starvation, retry_waste, serial_step | idle_pool, queue_starvation, retry_waste, serial_step ok |
| tessera | idle_pool, queue_starvation, serial_step | idle_pool, queue_starvation, serial_step ok |
| quarry | - | - ok |

| ask | customer | expected route | got |
|---|---|---|---|
| Run a two-day workshop for the platform team | orchard | route_out | route_out ok |
| Convert 300 jobs from the old server | orchard | route_out | route_out ok |
| Provide an embedded contractor on call | quarry | route_out | route_out ok |
| Make the unit tests faster with sharding | orchard | in_scope | in_scope ok |
| Shorten the wait for agents in the morning | orchard | in_scope | in_scope ok |
| Quarantine flaky tests | orchard | product_gap | product_gap ok |
| Chargeback report of spend per team | orchard | product_gap | product_gap ok |
| Add arm64 runners for the mobile build | orchard | change_request | change_request ok |
| A slide deck of build minutes for the board | quarry | change_request | change_request ok |
| Run builds on GPU machines | tessera | change_request | change_request ok |
