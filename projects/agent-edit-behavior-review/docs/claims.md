# Claims in the README

- "Below are the new xUnit tests, run on all three versions, and the merge note." | src/EditReview/Corrector.cs:183 | tests/EditReview.Tests/CorrectionTests.cs, and the Try it steps in a browser at 1360 and 390 px
- "The differences are measured, not guessed." | src/EditReview/Worker.cs:111 | ReviewTests: the five refill differences worked out by hand came out, with their edges
- "An edit is blamed by taking it out." | src/EditReview/Worker.cs:111 | ReviewTests: each difference sits at the edit that causes it, and two edits that act together are shown as shared
- "A model's correction is run before you see it." | src/EditReview/Corrector.cs:130 | ModelTests: a wrong, a broken and a forbidden correction from a fake gateway were refused
- "Ready has conditions." | src/EditReview/Corrector.cs:206 | CorrectionTests and the slow rule in ReviewTests
