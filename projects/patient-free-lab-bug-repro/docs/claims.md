# Claims in the README and what was run

- "The page finds what matters: a family name of 21 characters and a given name of 11." | tests/SafeRepro.Tests/HandoffTests.cs:13 | `ALongNameKeepsOnlyTheLengthOfBothNames`. By hand: 21 + 2 + 11 = 34, the label has 30 columns
- "The error text in it comes from running the stand-in, so a name in the real error cannot slip through." | tests/SafeRepro.Tests/HandoffTests.cs:53 | `ANameInTheResultIsGoneFromTheErrorTextToo`
