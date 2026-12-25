# Claims in the README and what backs them

- "Names the model reads must be in the record." | src/drugintel/extract.py:50 | tests/test_extract.py; a stub model naming "fakemab" through the running app: refused, retried once, then the rules read it. With buyer and bought company swapped the answer passed, which the README says
- "A record that neither can read goes to a person." | src/drugintel/pipeline.py:113 | ran the weekly feed: "Sector outlook" is set aside and adds no row
- "A run can block a feed before it reaches the table." | src/drugintel/checks.py:3 | tests/test_pipeline.py; the broken feed is blocked with 3 of 3 set aside; tried 2 of 5 (passes) and 3 of 7 (blocks)
- "The briefing is checked against the table." | src/drugintel/report.py:23 | tests/test_extract.py; a stub draft that left out drugs was replaced; a draft with "costs $5" was accepted, which the README says; a draft saying Phase 4 for a filed drug was accepted
- "It works with no model." | src/drugintel/pipeline.py:99 | the five steps were clicked through on the live address; tests/test_pipeline.py runs with no gateway set

## Not run

- A real model on this machine: there is no gateway here. The live address read with its own gateway model.
- The Airflow file: Airflow was not installed. It was read, and it calls the same functions.
- `docker build`: the Debian package mirror the Dockerfile needs was not reachable, so the README gives the commands without Docker.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the Obesity tab after the weekly feed, with vexaglutide and its earlier name in the table.
- `docs/after.webp`: the "Last pipeline run" section after the weekly feed, with steps, checks, "What changed" and the record set aside.
