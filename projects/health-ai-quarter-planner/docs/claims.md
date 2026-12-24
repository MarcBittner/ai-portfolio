# Claims in the README and what was run to check them

- "The plan goes ahead with 5 of 10 pieces of work, worth $1.48m." | src/aiquarter/planner.py:476 | Pressed Reset sample data in the container. By hand: 570 + 300 + 380 + 140 + 90 = 1,480 thousand
- "The same list worked from the top delivers $570k." | src/aiquarter/planner.py:440 | Read on the first screen. By hand: only the readmission list (420 value + 150 penalty avoided) is live by its due week
- "The model now runs in the team's own cloud, the work is back, and the plan rises from $1.36m to $1.39m." | tests/test_app.py:52 | Walked in a browser at 1360 and 390 px. By hand: 570 + 300 + 400 + 90 = 1,360 and 570 + 300 + 380 + 140 = 1,390
- "A model may read the agreement, but each answer must copy its words from the text." | src/aiquarter/reader.py:239 | test_invented_quote_is_thrown_away, and a stand-in model that invented a quote in the running container
- "Where the two differ, the stricter answer is set and the line is marked for a person." | src/aiquarter/reader.py:262 | test_a_softer_model_answer_never_wins and test_a_stricter_model_answer_wins_and_is_flagged
- "A permission that only the model sees is shown but not applied." | src/aiquarter/reader.py:262 | test_a_yes_from_the_model_alone_is_shown_but_does_not_allow_anything
- "With no model, or a failed one, the plain rules answer alone, and the screen names which one read the text." | src/aiquarter/reader.py:210 | Container run with no address, a dead address (answer at once) and an address that hangs (answer after 25 seconds)
- "Decisions, dates and money come from code." | src/aiquarter/planner.py:476 | The model is called only from read() in reader.py, and planner.py does not import it
- "People from two sources are not linked in a table before the owner's yes is due." | src/aiquarter/planner.py:110 | test_people_are_not_linked_in_a_table_before_the_owner_approves_the_link
- "Wasted weeks count only inside the quarter." | src/aiquarter/planner.py:440 | test_wasted_weeks_are_counted_only_inside_the_quarter. By hand for the sample: 10 + 6.5 + 3 = 19.5
- "The server writes no files, but keeps up to 64 recent plans in memory." | src/aiquarter/main.py:45 | Read in the code, and docker diff of a used container shows no written file
