# Claims checked

- "A model answer without a real citation is thrown out." | src/main/java/dev/fanout/Assistant.java:55 | gradle test (uncitedModelAnswerIsReplaced, inventedCitationsAndOtherOrdersAreRejected) in a gradle:8.10-jdk21 container
- "Some false outcomes are caught by their words." | src/main/java/dev/fanout/Assistant.java:78 | gradle test claimThatContradictsTheRecordsIsReplaced
- "Without a model you still get an answer." | src/main/java/dev/fanout/Assistant.java:45 | pressed Ask on the live demo: "Built from the records (no model)", check "No model answered"
- "An answer with no citation, or with a number like [9] that points at no listed source, is replaced, and so is one naming another order in the form ORD-1002." | src/main/java/dev/fanout/Assistant.java:55 | second reader on a local run with a fake model: each case replaced
- "A repeated event is not processed twice." | src/main/java/dev/fanout/Pipeline.java:160 | published Event is delivered twice on the live demo: three "Already processed" lines
- "A delivery is tried up to 3 times, 30 simulated seconds apart, and a redrive starts the count again." | src/main/java/dev/fanout/Pipeline.java:17 | published Search index is unavailable on the live demo: attempts at +0s, +30s, +60s
- "The console keeps the latest 40 orders." | src/main/java/dev/fanout/Pipeline.java:22 | read the code
- "Press **Reset sample data**, then click order ORD-1004 in the table." | src/main/java/dev/fanout/Pipeline.java:61 | pressed both on the live demo; ORD-1004 was the fourth sample order

## Not run

The Try it steps were run on the live address. The web build ran in a node:22-slim container and gradle test and gradle bootRun in a gradle:8.10-jdk21 container. No Docker image was built.

## Pictures

pending

## Unsure

none
