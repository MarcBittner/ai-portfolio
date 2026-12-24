# Claims in the README, and how each was tried

- "Two people move, the project lands in week 10 and the total is $55k." | src/MovePlanner/Sample.cs:14 | SampleTests.The_sample_tells_the_story_the_readme_promises
- "On a project that needs a gaming licence, a person without one stays on the old project until it arrives." | src/MovePlanner/Simulation.cs:69 | SimulationTests.Waiting_for_a_licence_keeps_the_person_on_the_old_project
- "When there are more than 150,000 of them it tries fewer moves at a time and says so." | src/MovePlanner/Planner.cs:5 | SampleTests.A_portfolio_too_large_for_three_moves_gets_two_and_says_so
- "Random portfolios check that no single move or pair beats the advice." | tests/MovePlanner.Tests/PlannerTests.cs:117 | PlannerTests.Best_is_never_beaten_by_a_plan_tried_one_by_one
