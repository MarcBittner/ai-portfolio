# Claims

- "A redelivered job applies its effect at most once." | src/llmqueue/sim.py:74 | live page: 494 effects for 494 completed, 3 duplicate executions
- "Retries stop." | src/llmqueue/queue.py:49 | live page: 6 dead-lettered
- "The simulation uses the live queue code." | src/llmqueue/sim.py:36 | read: sim.run builds queue.Queue
- "With the values filled in, you see 3 duplicate executions, 6 jobs in the dead-letter queue and none lost." | src/llmqueue/sim.py:36 | live page printed 3, 6, 0
- "Seven checks pass, then all seven fail." | src/llmqueue/infra.py:28 | local lint of both plans

## Not run
The Try it steps were pressed on the live address with headless Chromium. No Terraform was run.

## Pictures
pending

## Unsure
None.
