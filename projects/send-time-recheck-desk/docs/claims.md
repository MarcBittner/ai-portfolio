# Claims and what backs them

- "All members, phone numbers, times and events are invented." | src/server/data.ts:3 | read the data file: one fixed list, fixed clock, 555-01xx phone numbers
- "14 repayment texts are queued from a 6:00 AM list, and three members have changed since." | tests/flow.test.ts:12 | vitest; counted the 14 lines of LIST and the 3 of MORNING_EVENTS by hand
- "The heading says 7 of 14 texts would be wrong." | tests/flow.test.ts:12 | vitest; by hand: M-1077 repaid, M-1103 STOP, M-1126 and M-1203 too early, M-1219 had 3 texts, M-1244 same phone, M-1188 old amount
- "The **Why** column gives the reason for each one: 6 are held and 1 has an old amount." | tests/flow.test.ts:79 | vitest; browser walk of the container at 1360 and 390 px
- "All 8 show **Unknown**, and two more members change." | tests/flow.test.ts:25 | vitest; browser walk of the container at 1360 and 390 px
- "The heading says 7 members were texted once and 0 twice." | tests/flow.test.ts:42 | vitest; by hand: 4 found at the provider + 3 sent on retry = 7, M-1307 held
- "A red box shows what sending all 8 again would have done." | tests/flow.test.ts:46 | vitest; by hand: the provider had M-1042, M-1150, M-1188 and M-1260, M-1150 repaid since, M-1307 replied STOP
- "**Recheck against live data** shows which texts are still right, and changes nothing else." | src/server/campaign.ts:50 | read the method: it stores verdicts and a message; the provider is not called
- "A plain send is refused until the retry has settled it." | tests/flow.test.ts:29 | vitest; two clicks on Send in the same tick in the browser gave one send and one refusal
- "Two profiles with one phone, or two attempts, share a key and lead to one text." | src/server/campaign.ts:211 | vitest: second timeout during the retry still ends with 7 texts to 7 phones
- "It rejects a draft with its own numbers, a link, a blocked word or no STOP line." | tests/copy.test.ts:13 | vitest; a stand-in gateway with good, bad, malformed, failing and hanging answers
- "The server keeps 300 campaigns and drops the one unused for longest." | tests/api.test.ts:42 | vitest
- "With no gateway, no answer within 20 seconds, or a rejected draft, the standard wording stays." | src/server/ai.ts:45 | ran the container with no address, a dead address and a gateway that hangs: 20 s, then the standard wording
- "`/metrics` gives the counters of all visitors since the server started, as plain text." | tests/api.test.ts:39 | vitest with two visitors
