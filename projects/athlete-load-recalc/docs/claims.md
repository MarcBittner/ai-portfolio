# Claims checked for README.md

The app ran against PostgreSQL 16. A browser script did the Try it steps, and SQL was sent straight to the database.

- "A half-moved table still gives the right answer." | src/main/java/demo/load/Readiness.java:114 | Compared both paths after a reset and one batch, 5,000 of 28,800 moved: 0 of 160 differ. A test does the same.
- "The queue lets the import answer first." | src/main/java/demo/load/Api.java:66 | Pressed both import buttons and read the times.
- "On our run the import took 124 ms with the calculation inside it and 8 ms with the queue." | src/main/java/demo/load/Api.java:66 | Read in the page: 124 ms and 7.7 ms, one run each for 40 athletes.
- "A failing job stops after three attempts." | src/main/java/demo/load/RecalcQueue.java:20 | Made one athlete fail: 79 done, 1 failed. Pressed retry with the failure off: 80 done, 0 failed.
- "The table shows 41 database queries for the old path and 2 for the new one." | src/main/java/demo/load/Readiness.java:60 | Read in the page.
- "The edited record is read from its form again, and 0 of 160 athletes differ." | src/main/java/demo/load/Migration.java:63 | Read in the page.
- "**Data:** 160 athletes in four squads with 180 days each, which makes 28,800 records." | src/main/java/demo/load/Store.java:13 | Read 28,800 records in the page after a reset.
- "An edit on the old screen does not leave an old number behind." | src/main/java/demo/load/Store.java:78 | Pressed the correct button after the full move: 1 record back to its form, 0 differ. A statement that sets the form and the number together keeps the new number.
- "a wrong value written straight into that column stays until that form changes." | src/main/java/demo/load/Store.java:83 | Wrote a wrong number with SQL. After two comparisons, one batch move and a write of the same form it was still there. A form with one more space cleared it.
- "The comparison counts the athletes whose last 28 days differ, and repairs nothing." | src/main/java/demo/load/Migration.java:63 | A wrong number in a recent record: 1 of 160 differ, twice. A wrong number more than 40 days old: 0 differ.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- The Docker build: no image was built. Dependencies for the Gradle build came through a local mirror of the public repository.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
