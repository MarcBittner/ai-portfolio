# Claims

- "Code writes the plan that runs." | src/auction_ops/gate.py:89 | read: final is the required steps from the signals; bypass read at api.py start_drill
- "A lagging standby is refused twice." | src/auction_ops/engine.py:106 | local run: hold, then bypass halted at verify_replica_lag
- "The gate holds a site outage when lag is over 5 seconds, and the lag check and promotion steps refuse it again." | src/auction_ops/gate.py:36 | local run, 420 s lag
- "The workflow keeps its place." | src/auction_ops/failover_workflow.py:22 | local run: smoke_test ran on worker-2
- "The cutover needs an approval." | src/auction_ops/failover_workflow.py:26 | local run: waited until Approve
- "An auction runs every 3 seconds, and after 14 of them the missed cut-off count goes from 2 to 3." | src/auction_ops/venue.py:10 | cycle 434 is the third miss, the board starts at 420; browser run showed 2 missed at the start
- "A seeded log of 500 auction cycles with 3 missed cut-offs." | src/auction_ops/venue.py:9 | read the constants
- "The board starts at cycle 420." | src/auction_ops/venue.py:11 | page showed 420
- "Nine, among them a site outage, a lagging or drifted standby, a sealed vault, a false alarm and a log line that tries to give orders." | src/auction_ops/scenarios.py:24 | counted nine

## Not run
- `pip install -e '.[dev]'` was run as `uv pip install` into a fresh environment. pytest passed 34 tests with `TEMPORAL_DEV_DIR` set to an existing folder.
- The page's live tick was watched for a few auctions, not all 14.

## Pictures
pending. There is no public demo, so they need a local run.

## Unsure
none
