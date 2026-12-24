# Where each claim is proved

- "Heart monitors sent wear time in days instead of hours for 13 days." | src/backfill/main.py:20 | counted 30 Oct to 11 Nov by hand; the fault itself is made in src/backfill/sandbox.py
- "The advice: 8 tables on a Medium warehouse for 58.6 credits." | tests/test_plan.py:224 | minutes added up by hand from the sample, then `pytest -q`
- "Rerunning only the bad days leaves 746 wrong and 312 doubled rows." | tests/test_sandbox.py:44 | `pytest -q`, and the button pressed in the container
- "A full refresh loses 25,407 rows of history." | tests/test_sandbox.py:46 | `pytest -q`, and the button pressed in the container
- "This plan leaves 0 in each column." | tests/test_sandbox.py:23 | `pytest -q`; also 45 random faults, dates, caps and retentions rehearsed on the final code without an unannounced wrong row
- "The advice moves to Small and names the two products that will be late." | tests/test_plan.py:137 | `pytest -q`, and the step done in the container
- "30 and 31 Oct are gone from landing before the repair reads them." | src/backfill/plan.py:443 | step 4 done in the container, headline read
- "A 28-day average stays wrong for 27 days after the last bad day." | tests/test_plan.py:30 | worked out by hand, then `pytest -q`
- "Sent rows stay as they were sent." | tests/test_plan.py:59 | `pytest -q`; the rehearsal counts changed sent rows and finds 0
- "Your own SQL: the rehearsal has no file or network access, 96 MB of memory and a 20 second limit." | src/backfill/sandbox.py:79 | six hostile statements sent to the container, all refused
- "Rehearsal data: 60 invented monitor returns a day." | src/backfill/sandbox.py:31 | read in the generator
- "Limits: up to 1,500 models." | src/backfill/project.py:13 | two plans with 1,443 models at once in a container with 256 MB: 28 seconds, 138 MB
