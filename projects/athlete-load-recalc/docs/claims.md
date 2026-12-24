# Claims checked for README.md

The app ran against PostgreSQL 16. A browser script did the Try it steps, and SQL was sent straight to the database.

- "A half-moved table still gives the right answer." | src/main/java/demo/load/Readiness.java:114 | Compared both paths after a reset and one batch, 5,000 of 28,800 moved: 0 of 160 differ. A test does the same.
- "An edit on the old screen does not leave an old number behind." | src/main/java/demo/load/Store.java:83 | Pressed the correct button after the full move: 1 record back to its form, 0 differ. Wrote a wrong number into the column with SQL: 1 of 160 differ.
- "The queue lets the import answer first." | src/main/java/demo/load/Api.java:66 | Pressed both import buttons and read the times.
- "On our run the import took 124 ms with the calculation inside it and 8 ms with the queue." | src/main/java/demo/load/Api.java:66 | Read in the page: 124 ms and 7.7 ms, one run each for 40 athletes.
- "A failing job stops after three attempts." | src/main/java/demo/load/RecalcQueue.java:20 | Made one athlete fail: 79 done, 1 failed. Pressed retry with the failure off: 80 done, 0 failed.
- "The table shows 41 database queries for the old path and 2 for the new one." | src/main/java/demo/load/Readiness.java:60 | Read in the page.
- "The edited record is read from its form again, and 0 of 160 athletes differ." | src/main/java/demo/load/Migration.java:63 | Read in the page.
- "**Data:** 160 athletes in four squads with 180 days each, which makes 28,800 records." | src/main/java/demo/load/Store.java:13 | Read 28,800 records in the page after a reset.

## Not run

- The live demo: this network refuses the address. The steps ran on a local copy.
- The Docker build: no image was built. Dependencies for the Gradle build came through a local mirror of the public repository.

## Pictures

- docs/main.webp and docs/after.webp are pending.

## Unsure

- scripts/live-urls.json lists another host name for the live demo than the one linked here. Neither could be opened.
