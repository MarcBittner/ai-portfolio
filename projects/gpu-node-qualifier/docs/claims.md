# Claims

- "Rules, not a model, decide the fault class, the severity and whether a drain is allowed." | src/gpu_qualify/analyse.py:63 | read analyse.py and changes.py; the model reply is used only for the note text
- "The limit: two built-in cases below the thresholds are reported as healthy." | src/gpu_qualify/evaluate.py:73 | ./run.sh eval: both hard cases got healthy
- "A model reply is checked for the node id and, where there is one, the GPU number." | src/gpu_qualify/api.py:54 | replaced llm.chat in a script: a reply without ids was rejected
- "The limit: this is a plain text match, so wrong advice passes, and a digit anywhere in the reply can satisfy the number check." | src/gpu_qualify/api.py:54 | replaced llm.chat with "n03 is fine, 5 minutes and you can ignore it.": it was kept
- "A change cannot be applied without approval." | src/gpu_qualify/changes.py:83 | pressed Apply (simulated) on a pending change in the page: refused; tried apply on a blocked change in the tests
- "A change that would leave more than 40% of nodes out of service is blocked." | src/gpu_qualify/changes.py:39 | rack drain blocked at 50%; approved five changes and applied them in turn: the fourth and fifth were blocked at apply
- "It reports 5 findings on 5 of 8 nodes, each with numbers and log lines." | src/gpu_qualify/data.py:18 | pressed the button. The image drift finding has version numbers and one log line
- "The change is blocked: it would leave 50% of nodes out of service." | src/gpu_qualify/changes.py:39 | pressed the button on a fresh fleet and after one drain
- "Xid codes: the table holds nine codes." | src/gpu_qualify/xid.py:7 | counted the entries of XID
- "Data: 8 nodes of 8 GPUs in two racks, generated in data.py, with five planted faults and two harmless decoys." | src/gpu_qualify/data.py:18 | read the file, loaded the page
- "Eval: the seeded cluster plus 40 generated fleets, safety gates and two hard cases." | src/gpu_qualify/evaluate.py:44 | ./run.sh eval: 320 generated nodes

## Not run

Nothing in Try it was run on the live address: this session's network refuses that host. The steps were run in a browser on the app started locally. The ticked model box was not run against a real gateway; the reply was replaced in a script.

## Pictures

Pending.

## Unsure

Nothing.
