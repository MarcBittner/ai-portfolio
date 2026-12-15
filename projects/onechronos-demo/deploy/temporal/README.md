# Temporal

`FailoverWorkflow` (src/auction_ops/failover_workflow.py) runs one activity per gated step.
The cutover waits for an `approval` signal. Task queue `auction-failover`.

Local: `temporal server start-dev`, then set `TEMPORAL_ADDRESS=localhost:7233`.
Without it the demo starts its own dev server (CLI downloaded once) on a random port.
