# Claims

- "A fixed rule places the services, so the numbers can be worked out again." | src/gpufleet/schedule.py:25 | GET /api/placement twice on the running app gave the same metrics; read the sort and min keys
- "A service marked as not spot-tolerant is never placed on a spot node." | src/gpufleet/schedule.py:9 | pytest test_no_spot_for_non_spot_workloads passed; checked manifest of chat-8b has NotIn spot and empty tolerations; reclaimed us-east and us-west and read the result
- "One approval covers at most 25% of the fleet's GPUs." | src/gpufleet/state.py:48 | POST approve F-ROLL without canary gave 409; canary gave 32 of 136 GPUs
- "The limit is per approval, not over time: five canary batches, one after another, roll the driver bump across the whole fleet." | src/gpufleet/state.py:39 | approved and applied F-ROLL canary five times (23.5, 23.5, 23.5, 23.5, 5.9 percent); no node was left
- "The server refuses to apply a change that has not been approved." | src/gpufleet/state.py:59 | POST /api/findings/F-ROLL/apply after reset gave 409 "not approved"
- "Compare Cost-aware placement with Baseline (spread): the same services cost 31.6% less per used GPU-hour." | src/gpufleet/schedule.py:60 | GET /api/placement returned cost_per_gpu_hr_saved_pct 31.6
- "The page shows 4 nodes reclaimed, 32 pods displaced, and 4 replicas of the reranker that cannot be placed." | src/gpufleet/schedule.py:68 | POST /api/preempt eu-west and the button in the page
- "It is refused because it touches all 136 GPUs." | src/gpufleet/state.py:51 | pressed Approve on the driver bump card
- "Press Approve canary batch, which approves 8 nodes, 23.5% of the GPUs." | src/gpufleet/state.py:40 | pressed the button
- "Data: 22 nodes with 136 GPUs and eight services, written in fleet.py." | src/gpufleet/fleet.py:80 | GET /api/fleet counted 22 nodes, gpus_total 136

## Not run

Nothing in Try it was run on the live address: this session's network refuses that host. The steps were run on the app started locally with the printed commands, in a copy of the folder.

## Pictures

Pending.

## Unsure

Nothing.
