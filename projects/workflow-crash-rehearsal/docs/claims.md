# Claims and where they are proved

- "**The verdict comes from the outside.** The app counts posts, proofs and emails at the services." | server/rehearse.ts:109 | `tests/rehearse.test.ts`, counts in `left`
- "With one failure, 12 of 22 runs go wrong." | tests/rehearse.test.ts:34 | test "without guards": 8 twice, 2 wrong, 2 missing
- "19 end right and 3 stop and ask a person." | tests/rehearse.test.ts:45 | test "with all guards nothing is wrong, and what cannot be known goes to a person"
- "Two runs break, both on the print proof." | tests/rehearse.test.ts:59 | one guard off, lookup; and the whole set in the browser
