# What backs the README

- "The planner has cancelled no order, a flat reserve one, and showing full stock three." | src/Hour.php:33 | page opened at 14:16 with buyers 2
- "The planner ends with 163 shipped and none cancelled." | src/Hour.php:33 | step 2 pressed in the page
- "The planner now takes more risk: 167 shipped and 9 cancelled." | src/Planner.php:30 | step 4 pressed in the page
- "The planner scores 159 on average, the flat reserve 146.3." | src/Hour.php:58 | step 5 pressed in the page
- "Without this, all channels drop to zero together." | tests/PlannerTest.php:94 | test of the last unit; seen before the change was made
- "At 5 to 1, a unit is shown when the chance to ship it is at least 5 in 6." | tests/PlannerTest.php:53 | Poisson table by hand
- "All three rules meet the same buyers with the same limits, and the two simple rules send the newest number too." | src/Hour.php:45 | tests/HourTest.php:65
