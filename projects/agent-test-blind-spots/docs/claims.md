# What backs the README

Each line: the sentence, where the code does it, what was run to try to break it.

- "8 green tests run every changed line, but 7 of 28 wrong versions pass too." | worker/src/test/java/blindspots/worker/CheckerTest.java:18 | The 28 were counted by hand line by line and the 7 worked out from the tests; `gradle test` and the running page agree.
- "All 9 tests are green and 6 gaps are left." | server/src/test/java/blindspots/server/ApiTest.java:42 | Guided path against the real server in the test, and pressed in a browser at 1360 and 390 px.
- "Open Invoice VAT to see tests that notice all 5 wrong versions, or My own code to paste a change of yours." | worker/src/test/java/blindspots/worker/CheckerTest.java:80 | The 5 were listed by hand; the test compares the whole set.
- "The gaps do not come from a model." | worker/src/main/java/blindspots/worker/Checker.java:87 | The worker that finds gaps has no model client and no environment variables; the gaps are the same with no address, a working one and a dead one.
- "A difference has to show twice." | worker/src/main/java/blindspots/worker/InputSearch.java:90 | A static counter in the code gives no false gap in `stateLeftByEarlierCallsIsNotADifference`.
- "The model only reads the ticket." | server/src/main/java/blindspots/server/TicketReader.java:49 | A made-up quote, a made-up number and an empty answer from a stand-in model were each dropped, in tests and on the page.
- "It works without a model." | server/src/main/java/blindspots/server/TicketReader.java:56 | Run with no address, a dead address and an address that is not one.
- "A person decides." | web/src/GapCard.tsx:77 | Every way to add a test starts from one of three buttons; an answer that does not compile adds no test.
- "The worker has a 64 MB heap, no environment variables and a 55 second limit." | server/src/main/java/blindspots/server/Worker.java:45 | A test that fills the memory is stopped and `/health` still answers.
- "One check runs at a time and four can wait." | server/src/main/java/blindspots/server/Worker.java:32 | 30 visitors at once in `aCrowdIsSentAwayAtOnceAndThePageStillAnswers`, 14 against the container with 256 MB.
- "one Java file and one test class of 20,000 characters each, no frameworks or mocks, at most 80 wrong versions." | server/src/main/java/blindspots/server/Api.java:19 | 30,000 characters are refused; a file with 960 possible mistakes was cut to 80 and the page says how many were left out.
- "It cannot find a rule that nobody wrote into the code." | worker/src/main/java/blindspots/worker/WrongVersions.java:86 | It only edits what is in the source, so a missing rule has no line to change.
