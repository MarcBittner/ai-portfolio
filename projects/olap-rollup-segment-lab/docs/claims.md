# Claims

Run on a copy of the folder in a scratch directory: `java -jar build/libs/app.jar --server.port=8700`, page steps in Chromium, probes with curl.

- "The report shows 30,000 events held as 6,148 stored rows, a 4.88x rollup, marked "exact"." | src/main/java/olap/Store.java:132 | pressed 1. Default rollup: "4.88x rollup, 30,000 events become 6,148 stored rows", "exact"
- "The second result scans 1 of 6 segments." | src/main/java/olap/Store.java:194 | pressed 4. One hour only: "segments scanned 1 of 6 (5 pruned by time)"
- "The events now fit in 48 rows, and the report reads 625x." | src/main/java/olap/Store.java:132 | pressed 2. Coarse rollup: "625x", "48 stored rows"
- "Events are summed when they are loaded." | src/main/java/olap/Store.java:110 | read the ingest loop; stored rows went 30,000 to 6,148, 48 and 12,556 for the three presets
- "Whole hours outside the time range are skipped." | src/main/java/olap/Store.java:194 | one hour range scanned 1 of 6; range 02:30 to 03:30 on hour rows returned only the 03:00 bucket, stated as the limit
- "The report checks the rollup against the raw events." | src/main/java/olap/Store.java:135 | read verify(); report said exact after each preset
- "With second buckets and all three fields it comes out larger than raw." | src/main/java/olap/Store.java:131 | posted SECOND with service, level, region: estBytesStored 1524068, estBytesRaw 1080000
- "**Size estimate:** 36 bytes for each raw event, against 40 bytes plus 4 per kept field for each stored row." | src/main/java/olap/Store.java:130 | read the formula: raw * 36, stored * (8 + 4 * fields + 32)
- "The page shows the first 40 rows of a result." | src/main/resources/static/index.html:50 | read showOut: rows.slice(0,40)

## Run

- `gradle test bootJar` on the copy: 5 tests, 0 failures. It needed an extra Gradle init script (outside the repository) pointing at a Maven Central mirror, because jar downloads from the default repository failed here.
- `java -jar build/libs/app.jar` was run with `--server.port=8700`.
- Try it steps 1 to 5: driven in Chromium (buttons in the printed order).

## Not run

- The live address: this session's network refuses the host.
- `docker build`: not run; the README does not print it.

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- None.
