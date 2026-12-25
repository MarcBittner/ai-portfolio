# Claims

- "A feed with too many bad rows stops the run." | src/etlcalc/engine.py:47 | bad_feed run halted; 6 rejects of 61 price rows, limit 8%; max 6/61 limit lets it through (engine.run)
- "The default limits live in a config file." | src/etlcalc/pipeline.yaml:12 | read engine.run and config.validate; stages hard-coded in engine.py
- "Results are checked after they are calculated." | src/etlcalc/engine.py:135 | bad_feed_tolerant with cap 0.0167: checks_failed, trades still returned
- "An impossible cap is refused early." | src/etlcalc/config.py:30 | cap 0.01 on the live page: Config rejected; cap 1/60 with bad feed: checks_failed
- "Five price rows and one duplicate security are rejected." | src/etlcalc/feeds.py:52 | button 2 on the live page

## Not run
- None.

## Pictures
- Pending: a later script takes docs/main.webp and docs/after.webp from the live address.

## Unsure
- None.
