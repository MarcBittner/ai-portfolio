# Claims

- "A value the rules pick up beats the model." | src/reconciler/intent.py:78 | stub model naming another model for the first sample was rejected; "two replicas" with stub replicas 5 was accepted
- "The note is checked for digits." | src/reconciler/narrate.py:36 | stub "This needs 9999 GPUs." replaced; "nine thousand GPUs" passed
- "A fix is planned before it is offered." | src/reconciler/reconcile.py:176 | pressed the context button: three options; fragmented capacity showed one "concurrency not met"
- "A tensor-parallel group lands on one node or not at all." | src/reconciler/cluster.py:89 | pressed fragmented capacity: 15 free, largest hole 5, 0/1 placed; test_gang_scheduling_needs_one_node
- "The first apply needs a name." | src/reconciler/api.py:115 | empty box gave "blocked: an approver is required"; fix button with empty box was logged as oncall
- "52 GPUs on eight nodes in three pools, coloured by tenant, with quota counters" | src/reconciler/cluster.py:13 | 3x8 + 2x8 + 3x4; seen on the page
- "In turn: blocked at 18 of 16 GPUs, 15 A100 GPUs free but no A100 node has 8, one node turns red while its services are placed again, and no fault." | src/reconciler/scenarios.py:28 | pressed the four buttons on a local copy
- "You see the error and three ranked fixes." | src/reconciler/reconcile.py:176 | pressed the context button
- "The first switches to fp8, a smaller number format." | src/reconciler/reconcile.py:156 | option 1 was fp8, 2 GPUs on H100
- "Runs 60 injected cases against a pass mark" | src/reconciler/evaluate.py:10 | python -m reconciler.evaluate printed 5 kinds of 12 cases, PASS
- "five kinds of case with 12 seeds each, scored on the diagnosed cause." | src/reconciler/evaluate.py:19 | read and ran
- "state is kept in memory for up to 200 browser sessions and is lost on restart." | src/reconciler/api.py:46 | read
- "A model reply of an unexpected shape can end in a server error." | src/reconciler/reconcile.py:28 | stub {"tenant":["a"]} raised TypeError
- "The limit: they miss "two replicas" and "50 users at once", and read "1,500 concurrent" as 500." | src/reconciler/intent.py:52 | second reader sent 1,500 concurrent users: spec got 500
- "Of each GPU's usable memory, 90% by default, what is left after the weights and a 2 GiB overhead holds the KV cache." | src/reconciler/reconcile.py:12 | read DEFAULTS gpuMemoryUtilization 0.9 and sizing.size

## Not run

- The live address: this session's network refuses it, so the steps were done in Chromium on a local copy.
- With a real model: none was available. A stub stood in for it.

## Pictures

- `main.webp` and `after.webp` are pending. The old `screenshot.png` is too large and is no longer linked.

## Unsure

- That the live address serves this code.
