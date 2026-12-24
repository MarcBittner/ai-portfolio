# Claims in the README and what backs them

- "The ticket history says 77.4 %." | web/src/engine/sample.test.ts:39 | `npm test`; by hand 24 / 31 = 77.4 %. The report has 27 / 28 = 96.4 %.
- "That is a credit of $5,760 that its own figures do not show, with three business days left to dispute." | web/src/engine/sample.test.ts:42 | `npm test`; by hand below 80 % is 12 % of 48,000 = 5,760. From 14 December the 15th, 16th and 17th are left.
- "Two bars show the same ticket: 3 h 30 min their way, 12 h 20 min by the contract." | web/src/engine/sample.test.ts:46 | `npm test` and a browser; by hand 09:00 to 11:00 plus 11:40 to 22:00 = 12 h 20 min; 09:00 to 11:00 plus 20:30 to 22:00 = 3 h 30 min.
- "The credit above the list drops to $3,840, because P2 is now above 80 %." | web/src/engine/sample.test.ts:99 | `npm test` and a browser; by hand 25 / 31 = 80.6 %, so 8 % of 48,000 = 3,840.
- "Its window has closed, so $740 is lost." | web/src/engine/sample.test.ts:67 | `npm test`; by hand 19 / 22 = 86.4 %, below 90 %, so 4 % of 18,500 = 740. Five business days after 3 December is the 10th.
- "Every minute has a reason." | web/src/engine/clock.test.ts:162 | `npm test` compares each step with a case worked out by hand. Minutes the steps do not explain are named on the page when they are more than five.
- "Pellworth Endpoint's figures give a credit of $2,480 it does not owe: they count 12 hours the customer's own team held a ticket." | web/src/engine/sample.test.ts:56 | `npm test`; by hand 39 / 44 = 88.6 % gives 4 % of 62,000 = 2,480, and 40 / 44 = 90.9 % gives none. Tuesday 09:00 to 18:00 plus Wednesday 08:00 to 11:00 = 12 h.
- "For up to 12 lost tickets the app searches the combinations and shows the worst credit." | web/src/engine/review.ts:138 | `npm test`: the result for one, two and three lost tickets matches a case worked out by hand. The search also ends at 60,000 combinations.
