# Claims

Each line quotes a README sentence, names the code behind it and says what was run.

- "The waiting SEV1 update gets 5 problems: it says resolved, gives a suspected cause, has a wrong number, plays the damage down, and promises no next update." | src/factcheck/rules.py:87 | `tests/test_rules.py`, and the button pressed in a browser: five items listed
- "Errors climb to 22%, the update you just sent is marked wrong, and a correction waits in the Update box." | src/factcheck/seed.py:24 | steps 1 to 5 walked in a browser at 1360 and 390 px
- "Three at once." | src/factcheck/store.py:169 | page opened, three incidents listed, order checked before and after the correction
- "On the SEV2, customers get an update only after Legal signs that exact text" | src/factcheck/rules.py:87 | `test_legal_sign_off_releases_the_data_incident`: the signed text with one word added is refused
- "The check runs again when you send." | src/factcheck/store.py:65 | `test_an_unsupported_update_is_refused_at_publish_time`
- "A lost reply is not a failed send." | src/factcheck/store.py:87 | `test_lost_reply_is_reconciled_and_posts_once`, `test_lost_request_is_checked_again_before_resending`
- "Sent updates are read again when a fact changes." | src/factcheck/store.py:128 | `test_a_new_reading_makes_the_published_update_wrong_until_corrected`, `test_a_false_statement_cannot_be_replaced_quietly`
- "A language model may write, but code decides." | src/factcheck/ai.py:52 | mock gateways that answered well, said "fixed", sent junk, sent a 500 and stayed silent: only the first text was shown
- "The app keeps the 300 most recently used copies." | src/factcheck/api.py:16 | `test_visitors_do_not_disturb_each_other_and_old_copies_are_dropped`, and 400 copies requested from the container
