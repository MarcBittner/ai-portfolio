# Claims in the README

- "In the week of 16 Nov, 5 of 9 clients miss their contracted pick-up time." | web/src/plan.test.ts:166 | `npm test`, sample week as rostered
- "Late alerts fall from 179 to 4." | web/src/find.ts:50 | `npm test` compares the plan with an exhaustive search of the same plans and checks both counts
- "The plan is refused: it would hide confirmed incident A-0453." | web/src/plan.ts:277 | `npm test`, 4 hour and 1 hour grouping on the sample; also chosen by hand in the page
- "Under **Client by client**, set the contract of Ashcombe Community Hospitals to 99 and press **Find the cheapest fix** again." | web/src/find.ts:50 | `npm test` with the contract at 99: nothing passes by 16 Nov, the staffed night does with 8 weeks
- "In the sample it holds in 16; in the other 4 a Critical alert is late." | web/src/find.ts:178 | `npm test`, same 20 variations each time
- "Some contracts keep patient data in the US, so an analyst abroad may not open those alerts." | web/src/replay.ts:74 | `npm test`, a US-only alert waits two hours beside a free analyst abroad
