# Claims

- "Six checks apply seven guidelines, and the strictest finding wins." | src/uw_triage/rules.py:50 | pytest test_decision_matches_hand_label
- "The model's text does not change the call." | src/uw_triage/note.py:57 | read note.write: it returns note, source and rejected only
- "It is thrown out if it names a rule in the form "G-04" that no check raised, or lacks the letters of the call." | src/uw_triage/note.py:34 | pytest test_note_checks
- "Limit: "preferred" counts as stating "refer"." | src/uw_triage/note.py:41 | note.check accepted such a draft in the second reading
- "The note must cite a raised rule." | src/uw_triage/note.py:45 | pytest test_note_checks
- "Limit: "approval" and "_approved_" pass, and a note can cite correctly and still argue the wrong way." | src/uw_triage/note.py:43 | note.check accepted "approval" and "Brook County is fine" with the right figure and rule
- "The server does not record one with fewer than 15 characters." | src/uw_triage/api.py:53 | pytest test_loosening_override_needs_a_reason; live demo step 3
- "The gate compares each account with a label written from the guidelines." | src/uw_triage/gate.py:9 | live demo step 5
- "Ten accounts, quotable ones first, then by premium within each call" | src/uw_triage/rules.py:58 | pytest test_queue_puts_quotable_work_first; live demo queue
- "a busy gateway is tried up to three times, so a note can take minutes." | src/uw_triage/llm.py:42 | read llm.chat
- "Ages are counted from 2026." | src/uw_triage/data.py:16 | read rules.assess

## Not run

The Try it steps were done on the live address with a browser; the tests and server were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
