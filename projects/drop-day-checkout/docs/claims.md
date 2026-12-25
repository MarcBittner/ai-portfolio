# Claims and what was run to check them

Run on this code with Python 3.13: the printed commands in a scratch copy (6 tests passed, in-process stand-in), then the Try it steps in Chromium on that local server (port 8500) and on the live address, which reports Spanner and Pub/Sub emulators.

- "150 shoppers send 180 messages, because 30 are sent twice." | src/dropday/shop.py:36 | step 1 live and local: 180 messages from 150 shoppers, 30 repeats ignored
- "The result says no shopper was given stock twice." | src/dropday/static/index.html:98 | step 1 live and local
- "The result now says how many shoppers were given stock twice, and how many units that locks up." | src/dropday/static/index.html:96 | step 2 local: 10 and 11; six live API runs: five gave 10 and 11, one gave 14 and 15, so no number is printed
- "**Waiting in dead letter** shows 46." | src/dropday/shop.py:90 | step 3 live and local
- "The result calls them orders, but they are 46 messages from 37 orders, because repeats fail too." | src/dropday/shop.py:90 | counted traffic(Settings()) for size M: 46 messages, 37 distinct IDs
- "The waiting messages go through the same code." | src/dropday/shop.py:74 | step 4 live and local: 46 replayed, 0 waiting
- "**A repeat takes no stock.**" | src/dropday/shop.py:44 | pytest on the stand-in; step 1 live: 30 repeats, 0 units held twice
- "The match is on the order ID alone, so one shopper's two orders with different IDs are two orders." | src/dropday/shop.py:103 | read the key; Order has only order_id, size and qty
- "**The check and the stock change happen together.**" | src/dropday/gcp.py:130 | read reserve; ran the drops live on the emulators; rival writers not tried
- "**A failing order steps aside.**" | src/dropday/shop.py:93 | step 3 live: M held 0, other sizes sold, 46 dead-lettered after 138 failed tries (local run)
- "**The row count is an estimate.**" | src/dropday/shop.py:141 | rows_needed(2000, 10) gives 29, shown on the live page; one row per size is inserted at reset
- "The formula aims to keep each row at most 70% busy." | src/dropday/shop.py:144 | rows_needed(70, 10) gives 1 row, at exactly 70%
- "**Limits of a run:** 20 to 300 shoppers, and a sent-twice setting of 0 to 50." | src/dropday/app.py:16 | local API: shoppers 19 and 301 and setting 51 answered 422; 20 with 50 answered 200

## Not run

- The tests against the emulators, and the `Dockerfile` build: no emulator or Docker daemon was running here. The live address was used for the Google backend.
- Python 3.11 itself: the commands were run on 3.13.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README that I know of. The sentence that Pub/Sub may deliver a message more than once is about the service and was not forced here.
