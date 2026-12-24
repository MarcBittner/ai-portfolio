# What backs the README

Each line: the sentence, where the code or a test for it is, and what was run.

- "Read the first line: 3 of 7 promises will be late, and 1 of those dates cannot move." | web/src/model/story.test.ts:24 | `npm test`, and read on the page in Chromium. By hand for the bank: 5 days of writing end on 15 Jan, the only approver is on call until 22 Jan, 2 days of approval end on 26 Jan. That is after the last merge day, 21 Jan
- "All three wait for one person, the Certs lead." | web/src/model/story.test.ts:24 | `npm test`. By hand: the waits are 4, 5 and 6 days, 15 in all, as the page says
- "Under Keeps the most, one on-call swap and three days of coaching keep all 7." | web/src/model/story.test.ts:50 | `npm test`, and the button pressed in Chromium
- "Six minutes use up the error budget of secret reads, and the promise to Payments company slips to 8 Feb." | web/src/model/story.test.ts:56 | `npm test`. By hand: 99.99% of 28 days leaves 4.03 minutes, 2.5 are used, 6 more make 8.5. 11 Jan plus 28 days is 8 Feb
- "All 7 promises hold again." | web/src/model/story.test.ts:56 | `npm test`, and the button pressed in Chromium
- "Two pieces of unpromised work are stopped." | web/src/model/floor.test.ts:13 | `npm test`. By hand: 24 of 93 days are security or reliability, 25.8%. Without UI-31 and DEV-07 it is 24 of 80, 30%
- "At 35 it stops four, and at 40 a promise has to go too." | web/src/model/floor.test.ts:19 | `npm test`. By hand: 35% allows 68 days, 40% allows 60. The four unpromised pieces that may be stopped hold 28 of the 93 days and leave 65
- "The author never counts as an approver." | web/src/model/simulate.ts:102 | `npm test`, the case "never lets the author approve". Tried to break it by coaching the author: line 130 skips the owner
- "When outages use up a service's budget, only security and reliability work may merge there until enough of them are 28 days old." | web/src/model/simulate.ts:162 | `npm test`, the three error budget cases. An earlier wording was wrong for two outages
- "No change in the search lifts that." | web/src/model/advise.test.ts:50 | `npm test`: with a used-up budget the search offers nothing
- "First dates that cannot move, then the share for security and reliability, then the number of promises kept, then the price of the change." | web/src/model/advise.ts:75 | `npm test`, the cases for the fixed date and for the floor
- "Security work and dates that cannot move are never stopped." | web/src/model/changes.ts:30 | `npm test`, advise.test.ts:77 lists the stops the search may make
- "It then gives the date to offer the customer, unless that date cannot move or the work arrives after the 70 working days it looks at." | web/src/Detail.tsx:17 | The outage path in Chromium, and a date that cannot move in the sample
- "The server never receives it, so visitors do not see each other's changes." | web/src/App.tsx:65 | Two browsers side by side. The server has no route that takes data
- "A plan at the size limit can take half a minute." | web/src/model/advise.ts:154 | 40 people and 80 pieces of work: 15 seconds in Node on a cloud machine, on 24 December 2026
