# Claims in the README and what was run

- "If a story ends wrong, the page says which, and fixed rules write the repair." | src/test/java/bench/RepairTest.java:141 | `aModelAnswerThatFailsAStoryIsRefusedWithTheReason`
- "On a run without trouble, the repaired listener has to leave the same rows and send the same messages as before." | src/main/java/bench/Repair.java:117 | `aModelAnswerThatDoesLessWorkIsRefused`
- "One line changes, all stories run again, and the verdict turns green." | src/test/java/bench/RepairTest.java:70 | `theThirdAnswerNeedsOneChange`, and in the browser: 0 of 69 stories wrong
- "The verdict is **Do not merge**: the account holds 5500 cents and should hold 3500, because one payment arrived twice." | src/test/java/bench/BenchTest.java:55 | By hand: 1000 + 2000 + 2000 + 500 = 5500, right is 1000 + 2000 + 500 = 3500
- "Orders:** with two consumers, orders with at most two switches are tried." | src/main/java/bench/Bench.java:42 | `CHANGES = 2`
- "`@Async`, a second listener or an unknown option of `@Transactional` is refused with its line." | src/test/java/bench/BenchTest.java:290 | `whatWouldChangeTheVerdictIsRefusedAndNotSkipped`, `aSecondListenerIsNotLeftOutInSilence`
- "The explanations are fixed sentences, chosen by what happened in the story." | src/main/java/bench/Cause.java:8 | `theReasonFitsTheStoryThatIsShown`
