# Where each claim is checked

- "Users would wait about 88 seconds, and up to 90 more if a report is running." | tests/Rehearsal.Tests/RehearsalTests.cs:45 | by hand: 4,200,000 / 50,000 = 84 s for the index, plus (4,200,000 + 1,800) / 1,000,000 = 4.2 s for the foreign key; 90 is the field Longest report, because the script sets no lock_timeout
- "The same change becomes 13 smaller steps and passes." | tests/Rehearsal.Tests/RehearsalTests.cs:56 | pressed Build safe plan against the container and counted the rows of the table: 10 before the rollout, 3 after
- "The longest wait is 0.1 s, or up to 2 s more behind a running report." | tests/Rehearsal.Tests/JudgeTests.cs:86 | by hand: a batch of 5,000 rows / 50,000 per second = 0.1 s; the plan sets lock_timeout to 2 s
- "4.6 can come back only before step 11." | tests/Rehearsal.Tests/RehearsalTests.cs:153 | this test failed on the first version, which said 12; after step 11 a write by 4.7 is not seen by 4.6
- "**Waiting is observed, not looked up.**" | src/Rehearsal.Api/Rehearser.cs:89 | opened step 1 on the page: the 5 queries listed as waiting are the ones that hit the timeout
- "**A lock counts until COMMIT.**" | tests/Rehearsal.Tests/JudgeTests.cs:34 | 84 s + 4.2 s counted from the first lock; work done before the lock does not count
- "**Silent loss is tested.**" | tests/Rehearsal.Tests/RehearsalTests.cs:84 | also tried reads with other names: the answer is then no, because nothing was compared
- "**The way back is tested too.**" | tests/Rehearsal.Tests/RehearsalTests.cs:145 | steps 11 and 12 checked one by one
- "**The plan gets no trust.**" | tests/Rehearsal.Tests/RehearsalTests.cs:56 | the plans of three samples go through the same rehearsal; the downloaded files were also run with psql and with EF Core 8 on another PostgreSQL 17
- "One row per statement: its lock, its time and what users of each version see" | web/src/app/view.ts:22 | pressed each statement of the plan
- "One test cuts the connection at every step of the safe plan for the 4.7 rename." | tests/Rehearsal.Tests/RehearsalTests.cs:196 | runs 13 cuts, each must recover and pass
- "One rehearsal at a time, 15 seconds each." | src/Rehearsal.Api/Rehearser.cs:11 | sent a script that sleeps 60 s: refused after 15.1 s; six requests at once were all answered
