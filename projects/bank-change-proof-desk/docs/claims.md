# Claims in the README, and how each was tried

- "Both must survive the loss of one channel." | src/proofdesk/rules.py:142 | tests/test_rules.py: test_mail_plus_known_phone_plus_bank_name_is_verified, test_a_call_to_a_number_from_the_same_mailbox_adds_nothing
- "A contact changed through a mailbox in the last 90 days falls with that mailbox." | src/proofdesk/rules.py:14 | tests/test_rules.py: test_a_number_set_long_before_the_request_is_not_the_attackers, at 90 and 91 days
- "Answers belong to the account they were given for." | src/proofdesk/rules.py:70 | tests/test_desk.py: test_changing_the_account_after_the_yes_takes_the_yes_away, test_the_written_answers_do_not_prove_an_account_a_thief_sends_in
- "An old view cannot decide." | src/proofdesk/desk.py:91 | tests/test_desk.py: test_acting_on_an_old_view_is_refused, test_two_people_acting_at_once_leave_one_answer
