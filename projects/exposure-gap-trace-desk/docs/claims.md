# Where each number and strict sentence in the README comes from

- "7 of 10 people have an exposure record with errors." | src/test/java/tracedesk/TraceTest.java:108 | gradle test, and read on the page
- "The four lost lab results come back, but LAB-7003 now lands on the wrong person, and the replay is blocked." | src/test/java/tracedesk/TraceTest.java:57 | gradle test for the rule and the refusal; 4 gaps, then 1 gap (LAB-7003 for its owner) and 1 wrong entry, read on the page
- "The page says that these rules close every gap." | src/test/java/tracedesk/TraceTest.java:110 | gradle test, and read on the page
- "All 151 entries are in the right record." | src/test/java/tracedesk/TraceTest.java:128 | gradle test, and read on the page after the break
- "8 messages are sent and 0 entries change." | src/test/java/tracedesk/TraceTest.java:129 | gradle test, and read on the page
- "The gateway closes the list after 2,400 characters, so what arrives is valid JSON." | src/main/java/tracedesk/Pipeline.java:16 | the cut is worked out on whole samples in `arrive`; gradle test with a hand-worked length
- "An entry is replaced as a whole and a lower version never replaces a higher one, so with that rule a second replay changes nothing." | src/main/java/tracedesk/Pipeline.java:130 | gradle test sends the 8 finished messages again
- "Person IDs are masked in every trace." | src/test/java/tracedesk/ApiTest.java:42 | gradle test looks for nine digits in a row in the answers
- "The page counts the gaps and the wrong entries that each choice leaves, and an entry in a wrong record blocks the replay." | src/main/java/tracedesk/Trace.java:172 | gradle test with four wrong sets of rules
- "XML with a DOCTYPE is refused." | src/test/java/tracedesk/ReaderTest.java:22 | gradle test with an external entity
- "Limits: 1.5 MB for all files, 3,000 samples and results, 600 stays, 40 sites, 20,000 links between people and samples under any rule." | src/main/java/tracedesk/Reader.java:29 | gradle test with 600 stays and 800 samples, a body that is too large and too many links
- "It tests a repair before the replay and blocks one that would write into the wrong record." | src/test/java/tracedesk/TraceTest.java:133 | gradle test with four wrong sets of rules
- "The replay broke halfway: four messages are left" | src/test/java/tracedesk/TraceTest.java:124 | gradle test, and read on the page
