# Claims

- "A repeated delivery is not stored twice." | src/third_chair/engine.py:26 | run with faults: 20 deduped
- "A failing source keeps its place." | src/third_chair/engine.py:140 | event log: breaker open, cursor held
- "A new field name is checked before use." | src/third_chair/sources.py:40 | replay: 40 records read after mapping
- "Rules decide what is an advert." | src/third_chair/match.py:45 | read classify
- "A licence for the track stops a case." | src/third_chair/engine.py:223 | read; cases listed only unlicensed ads
- "The counters show repeats, retries and 40 records set aside." | src/third_chair/engine.py:18 | local page: AdShelf 40 dead-lettered
- "The 40 records are read again." | src/third_chair/engine.py:292 | replay_dlq returned 40

## Not run

- Live address: there is none. Try it steps 2 to 5 were run through the engine, not clicked in the page.

## Pictures

- pending

## Unsure

- none
