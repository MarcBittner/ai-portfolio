# Claims in the README

- "An agent cannot approve its own work." | tests/HandoffCall.Tests/EvidenceTests.cs:51 | dotnet test: own test, test read by a person, test by another agent, test "read" by another agent
- "It has 7 of 8 ticks, and 3 are still proved." | tests/HandoffCall.Tests/SampleTests.cs:23 | dotnet test, and counted by hand in sample.json: A2, A6 and A8 hold
- "That takes 20 working days, and 18 are left." | tests/HandoffCall.Tests/SampleTests.cs:46 | dotnet test, and by hand: 19 weekdays from Jan 4 to Jan 28 less the closed Jan 18
- "It has 9 of 9 ticks and misses the date by 3 days." | tests/HandoffCall.Tests/SampleTests.cs:31 | dotnet test, and by hand: 4 + 7 + 10 = 21 days on the Mac bench, 18 are left
- "It takes the opening, with 60 hours of help owed." | tests/HandoffCall.Tests/SampleTests.cs:66 | dotnet test, and pressed on the page
- "A test compares its cost with a plain search on 60 random cases." | tests/HandoffCall.Tests/PlannerTests.cs:110 | dotnet test
- "A case that fills them took 12 seconds on half a processor (26 December 2026)." | src/HandoffCall/Planner.cs:8 | the container with --memory 192m --cpus 0.5, one request with 6 prototypes of 16 criteria, 12 checks, 6 fixes and 4 waiting changes
- "The yearly amount counts at 60% when a customer signed, 25% when one asked, 5% when it is our own guess." | src/HandoffCall/Decision.cs:8 | dotnet test
