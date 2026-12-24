# What backs the README

- "If two share a buyer, device or address, they are scored in separate runs." | src/replaygate/replay.py:101 | `test_same_day_orders_cannot_see_each_other`: two orders on one device count 2 in the backfill and 1 in the replay
- "The rest of the day is split in two at random." | src/replaygate/replay.py:92 | `test_same_day_orders_that_share_only_an_amount_are_caught_too`: 80 orders that share only an amount; the count changes for more than 70. It passed as clean before the split
- "Data: 115,200 orders over 480 days, made in memory from a fixed seed." | src/replaygate/sample.py:11 | DAYS (480) times PER_DAY (240); `len(experiment().day)` printed 115200
- "It still leaks: 422 orders change, because a dispute takes days to reach the warehouse." | src/replaygate/experiment.py:32 | counted again with plain loops over the log, without the replay code: 898 changed orders for the submitted feature, 422 for Fix 1
- "On eight other seeds the submitted feature was stopped and Fix 2 passed, saving $7,049 to $12,374." | src/replaygate/sample.py:7 | the experiment run with seeds 1, 2, 3, 4, 5, 11, 13 and 14 at 96% approval on the settled weeks. Fix 2 saved 11,658, 7,049, 9,860, 7,955, 11,154, 10,485, 12,374 and 8,089
