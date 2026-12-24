# Claims

Sentences of the README, where the code backs them, and what was run.

- "**Trials** says **Do not merge**: 41 of 92 trials end wrong." | src/test/java/mergecheck/BenchTest.java:22 | `gradle test`; read on the page in a browser
- "The process dies after line 43, Kafka delivers order O-1 again, and the stock falls from 10 to 4 where 7 is right." | src/test/java/mergecheck/BenchTest.java:32 | `gradle test`; by hand: 10 less 3 is 7, less 3 again is 4; the replay read in a browser
- "The verdict turns to **No wrong end** in 134 trials." | src/test/java/mergecheck/WorkshopTest.java:33 | `gradle test`; the four repairs taken in a browser
- "In the text on the right, delete `FOR UPDATE` in line 37 and press **Check this handler**." | src/test/java/mergecheck/WorkshopTest.java:35 | `gradle test`; done in a browser
- "**Two events at the same moment** turns red again." | src/test/java/mergecheck/WorkshopTest.java:37 | `gradle test`; done in a browser
- "What it does not know is refused with the line number, so some good handlers are refused too." | src/test/java/mergecheck/InputTest.java:32 | `gradle test`
- "It has to do the same job, settle at least one kind of trouble and break none that worked." | src/test/java/mergecheck/WorkshopTest.java:41 | `gradle test`
