# Where the README sentences come from

- "8 are answered and 12 fail." | src/test/resources/features/stall.feature:9 | mvn verify, and pressed in the running container at 256 MB and half a processor; same count after three restarts. By hand: 1,000 / 600 gives 2 turns, 2 x 4 = 8, 20 - 8 = 12
- "The bigger pool now fails 14 of 40 orders." | src/test/resources/features/stall.feature:21 | mvn verify, and pressed in the running container at 256 MB and half a processor. By hand: (20 + 5) / 2 turns gives 13 connections, 13 x 2 = 26, 40 - 26 = 14
- "**Check before it, then compare the version** still answers all 40, from 4 connections." | src/test/resources/features/stall.feature:33 | mvn verify, and pressed Twice the load at 1360 and 390 px. True for the sample numbers
- "**Check before the transaction** is fast, but it approves one order that a colleague had raised above the credit limit meanwhile." | src/test/resources/features/stall.feature:26 | mvn verify, and pressed in the running container at 256 MB and half a processor
- "**Write it in the same transaction** loses three audit rows." | src/test/resources/features/stall.feature:53 | mvn verify, and pressed in the running container at 256 MB and half a processor
- "With the sample numbers it passes there and fails at twice the load." | src/test/resources/features/stall.feature:15 | mvn verify, and pressed in the running container at 256 MB and half a processor
- "With a check of 600 ms and a limit of 1,000 ms, two turns fit, so 4 connections answer 8 orders." | src/test/java/stall/LabTest.java:40 | mvn verify
- "The limit: the database is H2, and all parts share one Java process." | src/main/java/stall/lab/Lab.java:66 | read the code; the credit service listens on the loopback address of the same process
- "Up to 12 others wait, at most 20 seconds, and are then asked to try again." | src/main/java/stall/Gate.java:18 | 18 runs at once against the container: 14 answered, 4 were asked to try again, the longest wait was under 14 s
- "40 requests, 45 connections, dumps of 2 MB." | src/main/java/stall/lab/LoadRequest.java:6 | mvn verify; a 9 MB text and a pool of 46 are refused in words
