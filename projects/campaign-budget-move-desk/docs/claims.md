# What was run for the claims in the README

- "The bill is 9,579.67 zł of 10,000 zł. The shortcut would have billed 10,704.14 zł." | src/test/java/demo/budgetmove/DayTest.java:93 | sendingBothChangesAtOnceOverspendsWhenOneIsLost, and the walk in a browser at 1360 and 390 px
- "**A yes is not enough.** Spend from before the change may still be on its way." | src/main/java/demo/budgetmove/Channel.java:73 | anAnswerIsNotEnoughEither; with the wait taken out, four tests fail
- "**An old request cannot undo a newer one.** Each request has a rising number." | src/main/java/demo/budgetmove/AdSystem.java:65 | anOldVersionNeverReplacesANewerOne; with that line taken out, two tests fail
- "Two threads with the same event meet at the same lock, which covers the check and the sum together." | src/main/java/demo/budgetmove/SpendLedger.java:27 | aBurstFromSeveralThreadsAddsUpExactly, and six bursts of 200,000 events in a container with half a CPU
- "A test runs 400 invented days with random channels and faults. In each one the bill stays within the budget." | src/test/java/demo/budgetmove/DayTest.java:152 | noMixOfFaultsBillsMoreThanTheBudget; it also checks that the shortcut overspends on some of these days
- "The day unused for longest is dropped first, and a restart drops them all." | src/main/java/demo/budgetmove/Rooms.java:12 | 150 rooms were opened and 100 were left; after a container restart there were none
