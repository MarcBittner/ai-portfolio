# What the README says, and where it was checked

- "6 launches promised, 2 will ship." | web/src/model/words.ts:82 | vitest `the sample: people alone change nothing...`; read on the screen at 1360 and 390 px
- "Added up, launches wait 17 weeks for Clinical review and 3 for engineers." | web/src/model/words.ts:26 | counted by hand in the grid: Clinical 1 + 5 + 6 + 5, engineers 3
- "No launch ships sooner, and members helped a month fall from 31,000 to 0." | web/src/model/words.ts:33 | vitest words.test.ts; 310,000 x 10 points = 31,000 by hand; pressed in the browser
- "Now 5 of 6 ship and 95,750 members are helped a month." | web/src/model/advise.ts:106 | by hand: 31,000 + 21,000 + 23,400 + 16,150 + 4,200; vitest on the sample; pressed in the browser
- "The plan drops to 3 launches." | web/src/model/news.ts:21 | pressed in the browser: 95,750 falls to 70,550
- "Press **Check and repair the plan**: it keeps two decisions, changes one, and gets back to 4 launches." | web/src/model/advise.ts:36 | vitest `a reviewer on leave and a new ruling break the plan...`; pressed in the browser
- "**Search:** it tries the allowed plans of up to 3 changes, 3,573 for the sample." | web/src/model/advise.ts:17 | read on the screen after Find the best plan; 1 to 4 engineers per move are tried, vitest review.test.ts
- "The model gets 20 seconds and at most 60 calls an hour, then fixed rules write the note." | src/quarter_planner/note.py:46 | pytest cap and slow model; container run with a refused address, an unroutable address and a wrong address
- "In the plan they speed up ordinary code, not health logic." | web/src/model/plan.ts:103 | vitest `agents speed up ordinary code only`
- "A team whose pilot raised failed changes by more than 1 point may not use them." | web/src/model/plan.ts:42 | vitest `agents are refused...`; refused in the browser for Life Stages, 4% to 9%
