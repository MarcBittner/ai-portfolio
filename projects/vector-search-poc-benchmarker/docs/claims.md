# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called in Python.

- "Rules read the requirements." | src/vsbench/agent.py:58 | app: knowledge base showed 4 of 5 fields confirmed, values from the notes
- "The limit: the patterns are narrow, so some sample notes get the default recall target, and differences within 1% count as agreement." | src/vsbench/agent.py:21 | read parse_requirements: defaults 0.9 and 50
- "A design must meet the targets to be recommended." | src/vsbench/agent.py:92 | app: table marked passing designs; pytest -q passed
- "It needs the recall, latency and budget from the notes, and a hit rate of at least 0.8 and close to the best." | src/vsbench/agent.py:92 | app: checks listed those limits
- "A model may choose only among passing designs." | src/vsbench/agent.py:101 | pytest -q: unknown id and invented number rejected
- "Its pick must be one of the three cheapest that pass, and its reason is checked for unknown numbers." | src/vsbench/agent.py:102 | pytest -q test_model_pick_rejected_for_invented_number
- "The limit: the number check is loose and wording is not checked, so a reason can state a saving or gain that the table does not show." | src/vsbench/agent.py:127 | app: the model wrote "Higher recall" for a design with lower recall than the baseline
- "A known defect blocks the plan." | src/vsbench/health.py:49 | app: retail catalog NOT READY
- "Spelling drift in the filter field, a wrong vector size, or at least 15% copies, ignoring case and spacing, stop it being ready." | src/vsbench/health.py:17 | app: Eval showed every defective case not ready
- "The limit: it looks for these three, and the wrong vector size is a setting planted on the sample." | src/vsbench/corpus.py:197 | read inject: precomputed_dim=384
- "Cost is a projection." | src/vsbench/bench.py:30 | app: price card shown with an illustrative note
- "A table and chart compare 24 designs, followed by the checks on the chosen one and a script for the pilot." | src/vsbench/bench.py:39 | app: heading said 24 designs
- "Hit rate counts the right document in the top five." | src/vsbench/bench.py:23 | read HIT_K
- "Chunks of 40, 80 or 160 words; flat, sq8, ivf25 or ivf50 indexes; filter applied before or after the top results are cut." | src/vsbench/bench.py:19 | read the constants
- "Designs: chunks of 40, 80 or 160 words; flat, sq8, ivf25 or ivf50 indexes; filter applied before or after the top results are cut." | src/vsbench/bench.py:19 | read the constants
- "It calls helpers it does not define." | src/vsbench/agent.py:146 | app script used chunks, recall and p95_ms with no definitions

## Not run

- Try it steps 1 to 5 were done on the live address.
- The Run it block was run in a copy of the folder, without a gateway.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
