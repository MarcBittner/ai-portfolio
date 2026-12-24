# What was run for the claims in the README

- "The bill is 9,579.67 zł of 10,000 zł. The shortcut would have billed 10,704.14 zł." | src/test/java/demo/budgetmove/DayTest.java:96 | sendingBothChangesAtOnceOverspendsWhenOneIsLost, and the walk in a browser at 1360 and 390 px
- "**A timeout is not a no.** After a lost answer the desk keeps both caps, the old and the new, and counts the larger one." | src/main/java/demo/budgetmove/Channel.java:37 | aTimeoutIsNotAYesSoBothCapsCount
- "**A yes is not enough.** Spend from before the change may still be on its way." | src/main/java/demo/budgetmove/Channel.java:85 | anAnswerIsNotEnoughEither
- "**An old request cannot undo a newer one.** Each request has a rising number." | src/main/java/demo/budgetmove/AdSystem.java:65 | anOldVersionNeverReplacesANewerOne
- "Two threads with the same event meet at the same lock, which covers the check and the sum together." | src/main/java/demo/budgetmove/SpendLedger.java:27 | aBurstFromSeveralThreadsAddsUpExactly, and a burst of 200,000 events in a container with half a CPU
- "A test runs 400 invented days with random channels and faults. In each one the bill stays within the budget." | src/test/java/demo/budgetmove/DayTest.java:203 | noMixOfFaultsBillsMoreThanTheBudget; it also checks that the shortcut overspends on some of these days
- "Another 400 add wrong pasted reports." | src/test/java/demo/budgetmove/DayTest.java:170 | noPastedReportMakesTheBillExceedTheBudget; it failed until credits stopped freeing money
- "It lowers the booked spend, but frees no money to move." | src/main/java/demo/budgetmove/Channel.java:46 | aCreditDoesNotFreeMoneyThatWasAlreadyBilled
- "200 kB for a request, 10,000 pasted lines for a day." | src/main/java/demo/budgetmove/Day.java:18 | wrongInputGetsAPlainAnswer and aDayTakesALimitedNumberOfPastedLines
- "The day unused for longest is dropped first, and a restart drops them all." | src/main/java/demo/budgetmove/Rooms.java:12 | 150 rooms opened, 100 left; none after a container restart
