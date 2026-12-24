# What backs the README

Each line: the sentence, where the code does it, what was run.

- "The verdict is "Do not launch 40,000 devices on this design"" | src/main/java/outagereview/Review.java:91 | opened the page in Chromium at 1360 and 390 px, read the verdict
- "Four of the five steps from device to table show Breaks, each with its file and line." | src/main/java/outagereview/Review.java:111 | opened the page, read the five cards: Breaks, Breaks, Breaks, Holds, Breaks
- "Five fixes for 7.5 days of work make it "Ready for 40,000 devices"." | src/test/java/outagereview/PlannerTest.java:41 | by hand 5 + 0.5 + 1 + 0.5 + 0.5 = 7.5 days, x $1,400 = $10,500; test and page agree
- "Set Launch fleet to 60000 and press the button again." | src/test/java/outagereview/PlannerTest.java:55 | did it in Chromium: six fixes, 9.5 days, Spread the fleet over the interval among them
- "Spread the fleet over the interval joins the list: even an open gateway cannot take that many devices in one second." | src/main/java/outagereview/Simulator.java:81 | gateway takes 10,000 + 5,000 burst; asked the search for the set without this fix: the normal day fails
- "No set of the allowed fixes survives a 45-minute outage." | src/test/java/outagereview/PlannerTest.java:68 | the buffer of 60 readings x 30 s is 30 minutes and only firmware can raise it; the search over the cloud and backend fixes found no set
- "The app offers the longest one that holds, 26 minutes." | src/main/java/outagereview/Planner.java:75 | tries 44 minutes downwards; pressed the button in Chromium, the verdict turned to Ready
- "Compares what the design has at five steps with what it has to handle" | src/main/java/outagereview/Review.java:111 | counted the cards on the page: 5
- "Eleven fixes with editable costs, ticked by hand or found by search" | src/main/java/outagereview/Fix.java:7 | counted the enum constants and the rows on the page: 11
- "Normal day, cloud unreachable, database down: readings waiting, lost and parked over time, and the largest fleet that passes" | src/main/java/outagereview/Review.java:53 | opened the three tabs; the largest fleet is found by bisection to 2 % and shown as "about"
- "A setting on this path that it cannot read stops the review with the file and line." | src/test/java/outagereview/DesignReaderTest.java:110 | tests with hex, sums, macros, double defines, two gateway stages, a route limit, a REST API and unset variables: refused
- "A missing one takes the AWS default, and the page lists it." | src/test/java/outagereview/DesignReaderTest.java:18 | the sample leaves settings out; the test reads the default values and the list of them
- "So each set of fixes is written into the text, read back and played again, unless a plain sum already rules it out." | src/main/java/outagereview/Planner.java:119 | read the search loop and the two sums in Review.firstFailure; the test that verdict and search agree passes
- "A fix comes in one size, such as 25 readings to a request." | src/main/java/outagereview/Fix.java:25 | read the enum
- "Sets are tried in order of first-year cost, and the first that passes wins." | src/main/java/outagereview/Planner.java:111 | made the cap dear in the test: the advice changed to the next cheapest set
- "It is the cheapest of these eleven fixes only." | src/main/java/outagereview/Planner.java:103 | the search goes over the subsets of the enum only
- "After 20 seconds the search stops and says so." | src/main/java/outagereview/Main.java:39 | the test with no time left returns OUT_OF_TIME, for which the page has its own line
- "A key counts when it is made of values the device sends and the insert uses it." | src/main/java/outagereview/StoreSql.java:108 | eight key and conflict variants in the test; the patched SQL run on PostgreSQL 17 stored a repeated reading once
- "Your work stays in your browser, so visitors cannot change each other's and a restart loses nothing." | web/src/App.tsx:52 | eight searches for two programs at once got their own answers; stopped and started the container with the page open, then pressed Try again
- "A sample of 1,000 to 4,000 devices stands for a larger fleet." | src/main/java/outagereview/Simulator.java:37 | read the formula: never below 1,000 for a larger fleet, never above 4,000
- "A file may have 60,000 characters." | src/main/java/outagereview/Files3.java:27 | sent 65,000 characters: refused with a message
