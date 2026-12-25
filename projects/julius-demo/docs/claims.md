# Claims

- "**Start times are stated constants, not measurements.**" | src/julius_fleet/sim.py:5 | read; the screen printed them locally
- "**A cold session start waits for a boot lane.**" | src/julius_fleet/sim.py:30 | read _place; local burst showed cold starts up to 7.2 s
- "**Each tenant has its own rate limit.**" | src/julius_fleet/sim.py:31 | ran the noisy tenant scenario on a fresh fleet: 101 refused for one tenant, 0 for others
- "**The table and the probe apply one rule.**" | src/julius_fleet/sim.py:1 | ran locally: table and probe
- "**Starts, probes and settings changes go to an audit list.**" | src/julius_fleet/sim.py:52 | ran locally: 494 audit events shown
- "On a fresh start, 20 begin warm, 129 start cold and 51 are refused by the rate limiter." | src/julius_fleet/metrics.py:101 | pressed Burst of 200 sessions first on a local server
- "One tenant sends 150 starts at once and 101 are refused; the other two lose none." | src/julius_fleet/metrics.py:99 | run_scenario on a fresh fleet
- "With default settings a cold start takes 2.4 s, or 3.6 s on the graphics class, plus any wait for a free boot lane." | src/julius_fleet/sim.py:10 | 1600+500+300 and 2500+800+300
- "keeps the last 5000, and **Reset** replaces it with the entries of the example run." | src/julius_fleet/sim.py:39 | read AUDIT_CAP and reset
- "None of it is applied to anything." | src/julius_fleet/metrics.py:198 | read export; returns strings

## Not run
- No live demo exists, so the steps were walked on a local server.
- The pip line was checked in a separate virtual environment at the end of the batch.

## Pictures
pending

## Unsure
none
