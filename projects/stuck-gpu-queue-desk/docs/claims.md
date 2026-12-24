# What backs the README

Each line: the sentence, where it is in the code or the tests, and what was run.

- "**Lost host is back, queue is not** is loaded: 24 GPUs are busy, almost all for callers who have left, and 9,425 jobs wait." | tests/test_api.py:100 | pytest; the last minute of the chart shows 2.5 of 24 GPU minutes in time; the page shows 9,425
- "Waiting, adding 8 GPUs and purging do not bring the service back in 30 minutes." | tests/test_api.py:106 | pytest, and the page at 1360 and 390 px
- "**Park dead jobs** every 10 s does, in about 2 minutes, and loses no webhook job." | tests/test_advice.py:20 | pytest; the page shows 2 min and 0 webhook jobs lost
- "344 live jobs remain, none lost and none doubled." | tests/test_api.py:104 | pytest, and Kill it half way then Run the drain on the page
- "Six to nine ways out tried on this queue, one advised, and a form for your own mix" | src/stuckqueue/advise.py:62 | counted: six always, one more with spare GPUs, two more in a shortage
- "A quorum queue on RabbitMQ 4.0 to 4.2 deletes a job given back more than 20 times." | tests/test_real_broker.py:104 | 30 passes over 5 live jobs on 3.13.7, 4.0.9, 4.1.8, 4.2.9, 4.3.9 and 4.4.2: with the earlier script the queue was empty after pass 21 on 4.0, 4.1 and 4.2, and full on the others and on classic queues
- "After 15 returns the drain sends a live job again, confirmed first." | tests/test_drain.py:121 | pytest, and 45 passes on real quorum queues, 4.1, 4.2 and 4.4
- "It copies a dead job to a parking queue, waits for the broker's confirmation, and only then acknowledges the original." | tests/test_drain.py:93 | killed after each of 12 jobs in memory, and after 4 of 100 on real brokers
- "CI also runs it on real RabbitMQ brokers, with real workers and retrying callers: under 10% are served without the drain, over 90% with it." | tests/test_real_recovery.py:110 | pytest with TEST_AMQP_URL set; the share is of the callers of the last three seconds
- "On a test broker its first pass over the 9,425 sample jobs took about 10 s on a classic queue and 26 s on a quorum queue." | src/stuckqueue/drain.py:129 | measured 2026-12-24, RabbitMQ 4.4.2 in Docker on the same 4-core machine: 8.8 and 10.8 s classic, 25.7 and 25.9 s quorum
- "one first-in-first-out queue, any GPU can run any model, and GPU time varies by 15% around the log's average." | src/stuckqueue/sim.py:206 | read in the code
