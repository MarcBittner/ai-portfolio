# What was run for the claims in the README

- "The step runs two times, and there is one access number." | tests/test_desk.py:40 | test_a_lost_answer_gives_one_access_number, and the walk in a browser
- "A repeated step finds its earlier work." | src/filerdesk/steps.py:56 | the same test: try 1 States.Timeout, try 2 returns the stored number
- "A field it does not know stops the start." | src/filerdesk/asl.py:50 | test_a_field_the_runner_does_not_carry_out_is_refused, and test_unknown_fields_deeper_in_the_file_are_refused_too
- "The two take turns in the database, so an approval and a replacement cannot both win." | src/filerdesk/store.py:51 | begin immediate around both; test_an_approval_and_a_new_document_at_once_cannot_both_win and test_two_examiners_decide_at_once
- "What you send is stored until a reset, a restart, or until 200 newer rooms push it out." | src/filerdesk/desk.py:19 | 200 newer rooms were entered and the first was gone; a restarted container came back with the samples
- "**Limits:** 30 applications in a room, 25 runs for one, 64 KB for a request." | src/filerdesk/desk.py:19 | test_wrong_input_is_answered_in_words sends a longer request; the 31st application and the 26th run were refused
- "**Not included:** the template has not been deployed." | infra/template.yaml:5 | cfn-lint found no fault in the template; nothing was deployed
