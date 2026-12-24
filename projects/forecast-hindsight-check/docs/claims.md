# Claims and what was run for them

- "Its error reads 0.99 m/s, but 1.23 with what was known then." | tests/HindsightCheck.Tests/StoreTests.cs:306 | worked by hand from the 13 scored rows on the screen, 12.91 / 13 and 16.01 / 13; the test pins both
- "The backtest joins on Newest run time: 10 of 14 rows used data nobody had yet." | tests/HindsightCheck.Tests/StoreTests.cs:306 | counted on the screen, pinned by the test
- "With 4 h, one very late run still leaks." | tests/HindsightCheck.Tests/StoreTests.cs:119 | test: one leak, 3 Mar 09Z, its run came 1 h 40 min after the decision
- "The bars show the delays from 0 to 12 h in steps of 30 minutes: the shortest one with no leak is 9 h 30 min, and it ignores a newer run on 13 days." | tests/HindsightCheck.Tests/StoreTests.cs:306 | test on the sweep; the sweep is compared with the row check for each of its 25 delays in another test
- "All 14 rows are clean." | tests/HindsightCheck.Tests/StoreTests.cs:90 | test: 14 ok, 0 leaks, 0 stale, 0 without proof; also after both files were loaded
- "Choose Newest run time: the same backtest now has 12 bad rows instead of 10." | tests/HindsightCheck.Tests/StoreTests.cs:306 | test and browser walk, after loading the 5 Mar and 7 Mar files
- "A backtest where 10 of 14 rows used a run that had not arrived" | tests/HindsightCheck.Tests/StoreTests.cs:306 | same count as the screen
- "If both versions round to the same value, the app cannot tell which one was used." | src/HindsightCheck/Judge.cs:22 | read: values within 0.05 count as equal, the active version is tried first
