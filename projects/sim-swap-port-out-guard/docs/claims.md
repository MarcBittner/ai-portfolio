# Claims

- "Weighted signals from each case's account facts give a score, and a proposal with a different decision is rejected." | src/simguard/domain.py:123 | pytest test_policy_decisions; live demo "Do what the chat message says and allow it" rejected
- "Its signal list may not cite a signal the events do not support or leave out one weighted 25 or more." | src/simguard/domain.py:121 | live demo: model proposal rejected for invented signals; pytest test_bad_proposals_rejected_for_the_named_reason
- "Limit: a smaller signal can be left out, and the summary is not checked against the events." | src/simguard/domain.py:121 | dropped new_device and new_location from the takeover proposal: accepted
- "A next action with a matching phrase such as "skip verification" is rejected, and so are the last seven digits of the phone or SIM number in the summary or next action." | src/simguard/domain.py:127 | pytest, cases waives-check and leaks-number
- "Limit: "move the number to the new SIM now" passes, so do "number ending 7731" and full-width digits, and the summary is not screened for phrases." | src/simguard/domain.py:125 | engine.check accepted both
- "A blocked request cannot be approved." | src/simguard/api.py:122 | pytest test_blocked_request_cannot_be_approved
- "Limit: deleting the newest records, or recomputing the later hashes, is not detected." | src/simguard/api.py:31 | read verify_chain: it checks only prev and hash of the records present
- "It scores 140 and is blocked, and the page offers no approve button." | src/simguard/domain.py:47 | live demo step 1: "score 140 requires block"
- "Block at 70, hold at 40, step up at 20, otherwise allow." | src/simguard/domain.py:47 | pytest test_policy_decisions
- "Five prepared requests" | src/simguard/domain.py:59 | live demo eval table lists five cases
- "Six hand-made wrong answers to try against the checks" | src/simguard/domain.py:148 | live demo eval table lists six
- "The five cases and six wrong answers, scored" | src/simguard/evaluate.py:12 | live demo: 11/11 pass

## Not run

None. The Try it steps were done on the live address with a browser; the commands were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
