# Claims checked

- "The model can raise an action but not lower it." | src/main/java/lab/Triage.java:59 | checker: model cannot downgrade, model can escalate (102 checks passed)
- "Only three actions can come out of a reply." | src/main/java/lab/Triage.java:42 | checker: unknown action rejected
- "A halt that triage proposes waits for a person." | src/main/java/lab/Server.java:135 | live: triage of a ghost quote logged proposed, then approved by human
- "The eval can fail." | src/main/java/lab/FeedGen.java:28 | read the generator; labels are added where a fault is injected
- "Press **Run the 3-venue feed (seed 7)**. It reads 1593 raw lines written as cents, decimal strings and American odds, and shows raw lines beside their common form or the reason for rejecting them." | src/main/java/lab/Server.java:13 | live: 1593 raw events in
- "In the run for this page the small fallback model got 1 of 4." | src/main/java/lab/Server.java:168 | live: pressed Run the model on 4 context cases: 1/4
- "Buys on one venue and sells on the other when the two quotes are within 30 s, both are new since the last trade and the edge covers a 1.5 point fee plus 1 point, up to 300 contracts per market." | src/main/java/lab/Backtest.java:15 | read the code

## Not run

The Try it steps were run on the live address. The checker and server were also run in an eclipse-temurin:21-jdk container. No Docker image was built.

## Pictures

pending

## Unsure

none
