# Claims and where they are proved

- "**The verdict comes from the outside.** The app counts posts, proofs and emails at the services." | server/rehearse.ts:109 | `tests/rehearse.test.ts`, counts in `left`
- "With one failure, 12 of 22 runs go wrong." | tests/rehearse.test.ts:34 | test "without guards": 8 twice, 2 wrong, 2 missing
- "19 end right and 3 stop and ask a person." | tests/rehearse.test.ts:45 | test "with all guards nothing is wrong, and what cannot be known goes to a person"
- "Two runs break, both on the print proof." | tests/rehearse.test.ts:59 | one guard off, lookup; and the whole set in the browser
- "This app breaks a small AI workflow in 22 ways and shows what is left behind: a proof ordered twice, a wrong number published." | server/types.ts:21 | the list has 4 + 2 + 4 x 4 entries; counted by hand and in the browser
- "Then you switch on six guards and see which failure each one stops." | tests/rehearse.test.ts:64 | test "one guard off", one case for each guard
- "Code looks for each value word for word in the message and refuses the answer otherwise." | tests/reading.test.ts:12 | test "the check of a model's answer", with a changed digit, a cut number and half an answer
- "A lost answer is a request that gets no reply within 400 ms." | server/engine.ts:6 | the log of "Answer gets lost" in the browser
- "The runs repeat that reading, so 22 runs cost one model call." | server/app.ts:48 | only `/api/read` calls the model; `/api/run` takes the reading it is given
- "A real model gets 8 seconds to answer before the rules take over." | server/model.ts:11 | test "does not wait long for a model that hangs"
- "One run at a time for all visitors, up to 60 in line." | server/app.ts:22 | five visitors at once against the container: same results, one after the other
- "A message holds up to 2000 characters." | server/app.ts:11 | test "refuses a very long message"
