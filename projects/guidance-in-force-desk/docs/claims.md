# Claims and how they were checked

- "Checks each saved answer again on its own dates" | src/inforce/answers.py:227 | tests/test_answers.py::test_new_notice_marks_only_the_answers_it_changes, and test_a_refusal_by_the_model_stays_right_until_the_wordings_it_read_change
- "After the sample notice the desk is right on 14 of 15 questions, and the last expected answer is stale and needs a person." | src/inforce/answers.py:254 | Published the sample notice in the container and pressed Run release check. The rows were counted by hand.
- "The same search is right on 10 without dates, and on 8 if it takes the newest wording." | src/inforce/answers.py:254 | Same run. Before the notice the three counts are 15, 10 and 10.
