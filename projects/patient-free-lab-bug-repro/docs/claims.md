# Claims in the README and what was run

- "The page finds what matters: a family name of 21 characters and a given name of 11." | tests/SafeRepro.Tests/HandoffTests.cs:13 | `ALongNameKeepsOnlyTheLengthOfBothNames`. By hand: 21 + 2 + 11 = 34, the label has 30 columns
- "The error text in it comes from running the stand-in, so a name in the real error cannot slip through." | tests/SafeRepro.Tests/HandoffTests.cs:53 | `ANameInTheResultIsGoneFromTheErrorTextToo`
- "A phone number or a birth date written with other signs is found." | tests/SafeRepro.Tests/HandoffTests.cs:226 | `ANumberWrittenInAnotherWayInAFieldThatStaysClosesTheGate`: 419-555-0168, +1 (419) 555.0168, 01/05/1988 and 1988/01/05
- "The line it names has to be in the failing method." | tests/SafeRepro.Tests/AgentTests.cs:66 | `ARightAnswerIsTakenForEachTicket` for the five tickets, `AWrongAnswerIsRefusedWithTheReason` for a line outside
