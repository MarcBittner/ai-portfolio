# Claims and what was run

- "The assistant wanted to share eight facts about Maya, four may leave." | src/ShareGate/cases.json:17 | dotnet test: the stored case expects these four fields, and the page was read in Chromium
- "**Consent is checked again at each try.**" | tests/ShareGate.Tests/OutboxTests.cs:56 | dotnet test: consent removed after a lost answer, the retry is not sent
- "Five messages with an answer written down by hand" | tests/ShareGate.Tests/ApiTests.cs:60 | dotnet test, and the button pressed: 5 of 5
- "Real consent law for minors differs by state and is not modelled: here a staff member approves every referral for someone under 18." | tests/ShareGate.Tests/GateTests.cs:59 | dotnet test with ages 17 and 18
- "The message is not written to it, and a test looks for it in the file." | tests/ShareGate.Tests/ApiTests.cs:73 | dotnet test: a rare word in the message is searched in the database files
