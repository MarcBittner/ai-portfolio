# Claims in the README, and how each was tried

- "Two people move, the project lands in week 10 and the total is $55k." | src/MovePlanner/Sample.cs:14 | SampleTests.The_sample_tells_the_story_the_readme_promises
- "On a project that needs a gaming licence, a person without one stays on the old project until it arrives." | src/MovePlanner/Simulation.cs:60 | SimulationTests.Waiting_for_a_licence_keeps_the_person_on_the_old_project
- "When there are more than 150,000 of them it tries fewer moves at a time and says so." | src/MovePlanner/Planner.cs:5 | SampleTests.A_portfolio_too_large_for_three_moves_gets_two_and_says_so
- "Random portfolios check that no single move or pair beats the advice." | tests/MovePlanner.Tests/PlannerTests.cs:111 | PlannerTests.Best_is_never_beaten_by_a_plan_tried_one_by_one
- "**Cash reporting rewrite** lands in week 12, and its fixed date is week 10." | tests/MovePlanner.Tests/ApiTests.cs:41 | SampleTests.The_sample_tells_the_story_the_readme_promises, and the page in a browser; by hand: 6 weeks of 4 people and 6 weeks of 3 are 42, and 41 are needed
- "**Move nobody** costs $200k in late weeks." | tests/MovePlanner.Tests/ApiTests.cs:41 | SampleTests.The_sample_tells_the_story_the_readme_promises, and the page in a browser; by hand: 2 weeks at $90k and 1 week of the cluster move at $20k
- "The project now lands in week 13 and the total is $410k." | tests/MovePlanner.Tests/ApiTests.cs:41 | SampleTests.The_sample_tells_the_story_the_readme_promises, and the page in a browser
- "The three have no gaming licence for that site, join in week 9 and still have to learn the code." | src/MovePlanner/Simulation.cs:60 | read on the page after pressing the button
- "The panel names what slips: the room service app, by one week." | src/MovePlanner/wwwroot/app.js:186 | read on the page after pressing the button
- "The advice is now a different pair at $145k, and the box says why the last one fell." | tests/MovePlanner.Tests/ApiTests.cs:52 | SampleTests.Locking_the_first_pick_changes_the_advice, and the page in a browser
- "With nobody there to teach, learning takes twice as long." | src/MovePlanner/Simulation.cs:92 | SimulationTests.Learning_takes_twice_as_long_with_nobody_there_to_teach
- "A plan that keeps more fixed dates wins at a higher cost." | src/MovePlanner/Planner.cs:10 | PlannerTests.A_hard_date_beats_money_and_money_beats_nothing
