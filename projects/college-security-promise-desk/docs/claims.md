# Claims and where they come from

- "Every promise holds if 2 colleges accept a new date and 1 approves more hours." | src/promise/main.py:118 | pytest test_plan_calls_note_and_file_agree
- "Below it: if nobody decides, 5 of 26 dates break." | src/promise/explain.py:68 | pytest test_the_story_the_sample_tells names the five
- "Now one promise breaks: the exercise is done four working days late, and no other set of moves saves it." | src/promise/choose.py:267 | pytest test_the_story_the_sample_tells, which also asserts that the solver proved the result; same click in a browser
- "Outside help costs $6,960 and no date breaks or moves." | src/promise/main.py:183 | 24 h at $290 by hand; pytest test_a_refusal_breaks_a_promise_and_outside_help_mends_it
- "19 extra hours from the team do the same." | src/promise/main.py:183 | read in a browser after Compare: 0 broken, 0 moved, 19 h
- "One college still has to approve more hours after its incident." | src/promise/explain.py:122 | by hand: 24 + 26 + 10 + 10 + 24 = 94 h planned, 76 h bought, 18 h over
- "The answer is no for the wanted Friday and yes a week later, but the contract does not cover the work." | src/promise/answer.py:40 | read in a browser after steps 1 to 4
- "Each rule is solved to its best value and held there before the next, so a contract date cannot push out a legal one." | src/promise/choose.py:22 | pytest tests/test_against_brute_force.py, first six ranks of 60 random plans
- "The contract's notice period decides." | src/promise/tables.py:70 | pytest test_a_date_moves_only_when_there_is_still_time_for_notice
- "Name who made a fix, and the retest goes to someone else." | src/promise/choose.py:83 | pytest test_nobody_checks_their_own_fix
- "It leaves handovers out, so the real gap can be larger." | src/promise/explain.py:23 | pytest test_the_shortage_names_the_work_the_people_and_the_gap; the sample's 154 h and 148 h added by hand
- "Incident and legal work goes on, and the app shows what you carry." | src/promise/explain.py:143 | pytest test_a_college_that_refuses_to_pay_loses_contract_work_but_not_the_incident
- "Large tables can reach the time limit of 12 seconds or the memory limit of 90 MB." | src/promise/apart.py:10 | 25 people, 30 colleges and 70 pieces of work sent to the container at 256 MB: a plan after 12.5 s, marked as not proven, and /health answered meanwhile
- "The solver runs in its own process, so the server stays up." | src/promise/apart.py:31 | pytest tests/test_apart.py
- "The screen then says that a better plan may exist." | src/promise/choose.py:197 | pytest tests/test_out_of_time.py
