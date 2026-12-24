# What was run for each strong sentence and number in the README

- "The headline reads *97 vehicles on your dealers' sites are advertised too low*." | tests/OfferDesk.Tests/DeskTests.cs:76 | xUnit guided path; also counted from the API answer and read in Chromium at 1360 and 390 px
- "It says 135 cleared updates." | tests/OfferDesk.Tests/DeskTests.cs:77 | xUnit guided path: 131 new, 2 taken down, 2 removed; button read in Chromium
- "Eleven sites confirm." | tests/OfferDesk.Tests/DeskTests.cs:79 | xUnit guided path: all 12 sites but one settle; walked in Chromium
- "The site already had 8, which are not sent again." | tests/OfferDesk.Tests/DeskTests.cs:83 | xUnit guided path; the write counter of each site offer is checked in the test after it
- "The preview says 15 holds clear, and that 16 live offers are really too low." | tests/OfferDesk.Tests/DeskTests.cs:88 | xUnit guided path; one lease worked out by hand: 366.25 with $7,500, 559.82 with $750
- "This time it says 16 cleared updates." | tests/OfferDesk.Tests/DeskTests.cs:91 | xUnit guided path; button read in Chromium
- "Five holds remain, each with its reason and a way to settle it." | tests/OfferDesk.Tests/DeskTests.cs:94 | xUnit guided path; approve, correct and keep were each pressed in Chromium
- "The last 30 changes, publishes and answers from a site" | src/OfferDesk.Api/DeskStore.cs:143 | read in the code; the list was opened after a full path
- "Each number is the best combination the bulletin allows." | tests/OfferDesk.Tests/RuleTests.cs:59 | xUnit with amounts worked out outside the app; one finance payment recomputed by hand: 1006.01, shown as $1,007
- "A number that moves more than 20% from the last one shown is held." | tests/OfferDesk.Tests/RuleTests.cs:168 | xUnit: held, approved for exact numbers, held again when they change
- "If the live number is too low while someone decides, publishing switches it to "Call for price", unless you untick that box." | tests/OfferDesk.Tests/RuleTests.cs:199 | xUnit, and the choice in web/src/view.test.ts
- "Each write has a version, and a site refuses an older one." | tests/OfferDesk.Tests/DeskTests.cs:116 | xUnit sends the late old write and reads the site
- "If the desk has moved on, it is refused and told what happened." | tests/OfferDesk.Tests/DeskTests.cs:139 | xUnit with eight at once; two browser tabs of one desk in Chromium
