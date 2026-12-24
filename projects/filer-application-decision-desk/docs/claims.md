# What was run for the claims in the README

- "The step runs two times, and there is one access number." | tests/test_desk.py:40 | test_a_lost_answer_gives_one_access_number, and the walk in a browser
- "A repeated step finds its earlier work." | src/filerdesk/steps.py:52 | the same test: try 1 States.Timeout, try 2 returns the stored number
- "A field it does not know stops the start." | src/filerdesk/asl.py:47 | test_a_field_the_runner_does_not_carry_out_is_refused
- "Decision and replacement take turns in the database, so one of them is refused." | src/filerdesk/store.py:51 | begin immediate around both; test_two_examiners_decide_at_once and test_a_replaced_document_takes_the_decision_away
- "What you send is stored until a reset, a restart, or until 200 newer rooms push it out." | src/filerdesk/desk.py:18 | read the delete in enter
- "**Limits:** 30 applications in a room, 25 runs for one, 64 KB for a request." | src/filerdesk/desk.py:18 | test_wrong_input_is_answered_in_words sends a longer request
- "**Not included:** the template has not been deployed." | infra/template.yaml:3 | cfn-lint found no fault in the template; nothing was deployed
