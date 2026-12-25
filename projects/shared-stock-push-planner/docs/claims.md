# What backs the README

- "The planner has cancelled no order, a flat reserve one, and showing full stock three." | src/Hour.php:29 | page opened at 14:16 with buyers 2
- "The planner ends with 163 shipped and 3 cancelled." | src/Hour.php:29 | step 2 pressed in the page
- "The planner now takes more risk: 167 shipped and 9 cancelled." | src/Planner.php:27 | step 4 pressed in the page
- "The planner scores 159.1 on average, the flat reserve 146.3." | src/Hour.php:51 | step 5 pressed in the page
- "Without this, two sold-out channels would both offer the same last unit." | tests/PlannerTest.php:93 | the test of the last unit fails with 1 and 1 when that line in Planner.php is taken out
- "At 5 to 1, a unit is shown when the chance to ship it is at least 5 in 6." | tests/PlannerTest.php:31 | Poisson table by hand
- "All three rules meet the same buyers with the same limits, and the two simple rules send the newest number too." | src/Hour.php:41 | HourTest, first changed goes first and carries the newest number
- "On the sample, 2 is the best flat reserve from 0 to 8." | src/Hour.php:51 | 100 hours for each of 0 to 8, no outage, cost 5: 119.6, 139.2, 146.3, 145, 141.1, 136.2, 131.3, 127.1, 122.6
