# What backs the README

- "Orders of one day cannot see each other." | src/replaygate/replay.py:85 | `test_same_day_orders_cannot_see_each_other`: two orders on one device count 2 in the backfill and 1 in the replay
- "Data: 115,200 orders over 480 days, made in memory from a fixed seed." | src/replaygate/sample.py:11 | DAYS (480) times PER_DAY (240); `len(experiment().day)` printed 115200
- "On eight other seeds the submitted feature was stopped and Fix 2 passed, saving $7,050 to $12,374." | src/replaygate/sample.py:7 | the experiment run with seeds 1, 2, 3, 4, 5, 11, 13 and 14 at 96% approval on the settled weeks. Fix 2 saved 11,659, 7,050, 9,860, 7,955, 11,154, 10,485, 12,374 and 8,089
