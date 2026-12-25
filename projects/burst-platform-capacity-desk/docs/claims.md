# Claims

- "After the listed changes each layer is under the saturation line." | src/burst_desk/capacity.py:83 | live page, payday: after table all ok
- "The API pods reach their node limit and stay at 98%, and the page says to add load shedding and retry budgets." | src/burst_desk/api.py:47 | live page, outage-retry-storm: pods 98%, advice shown
- "With a shard target of 3, the longest path drops from 30.8 to 9.6 minutes." | src/burst_desk/ci.py:44 | live page: 30.8 min to 9.6 min
- "Load divided by capacity names the bottleneck." | src/burst_desk/capacity.py:80 | live page: payday bottleneck crdb at 147%
- "A hot key is fixed by changing the key." | src/burst_desk/capacity.py:94 | live page: primary key change in the plan
- "While one range takes 46% of writes, adding database nodes does not raise capacity, so once the database reaches 70% the plan switches to a hash-sharded index." | src/burst_desk/capacity.py:40 | read capacity(): min(nodes x 700, 700 / 0.46) with six nodes
- "Four rules cover owner, consumer count, replica count and public access to a database." | src/burst_desk/iac.py:22 | live page listed four checks
- "The limit: a spec refused by these rules is still rendered, and the `cpu` and `memory` strings are copied into the code unchecked." | src/burst_desk/iac.py:37 | POST /api/spec with a quote and newline in cpu returned it in the Terraform text; owner ops still rendered
- "With the default target of 3, unit and integration tests are each split until a shard meets it, counting 0.4 minutes of overhead." | src/burst_desk/ci.py:37 | live page: unit 6 shards at 2.7, integration 4 at 2.6
- "900 requests per second at baseline." | src/burst_desk/capacity.py:11 | live page showed 3600 for payday
- "Scenarios multiply it by 1, 4, 9 or 14, and 62% of requests reach the database, the message topic and the workflow workers." | src/burst_desk/api.py:14 | live page: 2232 of 3600
- "The database is saturated because 46% of writes land on one range." | src/burst_desk/capacity.py:22 | live page, payday: database 147%, note shows 46%
- "From 97% up the page shows "queue grows" instead." | src/burst_desk/capacity.py:64 | live page: rows at 147% and 98% showed queue grows
- "The limit: the 46% is a constant in the model." | src/burst_desk/capacity.py:22 | read the constant hot_key_share

## Not run

- The Dockerfile was not built. The tests were run with Python 3.13, not 3.11.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
