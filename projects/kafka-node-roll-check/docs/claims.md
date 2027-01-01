# Claims in the README

- "EKS picks nodes at random, so the app plays all 720 orders of the sample and shows the worst." | src/noderoll/roll.py:16 | POST /api/check on the sample: orders tried 720, all true. The random choice is in the EKS user guide, page "managed node update behavior"
- "The limit: large clusters get a random sample of at least 10 orders, and the page says so." | src/noderoll/roll.py:404 | 60 brokers with 30,000 partitions: 10 orders tried, all false, and the page writes "10 random orders"
- "An error or timeout counts as lagging." | src/noderoll/gate.sh:33 | tests/test_gate.py: kafka-topics.sh fails, the budget stays closed for 2 s and no eviction passes
- "With a disruption budget alone, three real Kafka brokers refused 2,679 writes." | docs/lab-ready.json:33 | recorded by lab/measure_roll.py, checked in tests/test_lab.py
- "With the gate they refused none." | docs/lab-gate.json:33 | recorded by lab/measure_roll.py, checked in tests/test_lab.py
- "The limit: the forecast said 9.8 s of refusals and 14.2 s were measured, so trust the verdict more than the clock." | tests/test_lab.py:29 | the forecast is computed again from the recorded speeds in each test run
- "At 0:02:30 the budget sees 6 of 6 pods Ready and lets broker 4 go, while broker 3 is 11.2 GB behind." | src/noderoll/roll.py:306 | by hand: 150 s down x 74.4 MB/s of copies = 11,160 MB; the page shows the same at event 3
- "The verdict turns to GO, after 37 min 17 s." | src/noderoll/roll.py:306 | the guided path pressed in Chromium at 1360 and 390 px
