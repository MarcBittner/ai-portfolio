# What backs each claim

Each line quotes the README, names the code, and says what was run to try to break it.

- "The rota has 16 of 16 seats filled, and 4 things break." | src/RotaDesk/Sample.cs:43 | `The_sample_looks_full_and_breaks_in_four_ways`; read on the first screen at 1360 and 390 px
- "One is easy to miss: US clocks change on 14 March, so the night shift starts at 05:30 in India, before the contracts allow." | src/RotaDesk/Clock.cs:46 | `Night_starts_at_0630_in_india_before_the_change_and_0530_after`; worked by hand: 20:00 at UTC-4 is 05:30 at UTC+5:30
- "Compare Least change (4 seats move), Fairest load and Lowest cost, then press Use this rota." | src/RotaDesk/Advisor.cs:41 | pressed in a browser; the four yellow seats in docs/detail.png were counted
- "Shows who can fix each application in every shift, what breaks, three repaired rotas, and each person's load, hours and cost." | src/RotaDesk/Checker.cs:64 | read in the grid; Dana worked by hand: 2 x (2 + 2.25 + 2) = 12.5 h, 2 x 400 + 12.5 x 75 = 1737.50, load 46 + 8 + 12.5 = 66.5
- "Rules and search decide everything about the rota." | src/RotaDesk/Program.cs:50 | the model is called on this one address, which returns a name and dates and no rota
- "If none answers in 12 seconds, or a check fails, built-in rules read the dates." | src/RotaDesk/Program.cs:9 | run with no address, a refused one, a malformed one and one that accepts and stays silent (12.2 s); `A_wrong_model_answer_is_dropped_for_the_rules`
- "No rule is bent to fill a seat." | src/RotaDesk/Solver.cs:143 | `No_rule_is_broken_to_fill_a_seat`, and the largest allowed plan leaves only empty seats and broken promises
- "On 60 random small teams, each of the three goals must equal the best permitted rota." | tests/RotaDesk.Tests/ExhaustiveTests.cs:12 | the three exhaustive tests, one for each goal
- "Those teams have 4 people and 2 weeks." | tests/RotaDesk.Tests/ExhaustiveTests.cs:17 | read in the test
- "Nobody is on call two weeks running." | src/RotaDesk/Solver.cs:149 | `Rest_weeks_nights_leave_and_double_booking_are_each_named`; a name put in by hand can break it, and the checker then reports it
- "The server stores nothing, so a restart loses nothing and visitors cannot see each other." | web/src/App.tsx:30 | container stopped and started with a pasted team open, then reloaded; `Two_visitors_at_once_get_their_own_answers`
