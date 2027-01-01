# Claims in the README

- "All 720 orders of the sample" | src/noderoll/roll.py:16 | POST /api/check on the sample: orders tried 720, all true
- "An error or timeout counts as lagging." | src/noderoll/gate.sh:30 | tests/test_gate.py: kafka-topics.sh fails, the budget stays closed for 2 s and no eviction passes
- "At 0:02:30 the budget sees 6 of 6 pods Ready and lets broker 4 go, while broker 3 is 11.2 GB behind." | src/noderoll/roll.py:106 | by hand: 150 s down x 74.4 MB/s of copies = 11,160 MB; the page shows the same at event 3
