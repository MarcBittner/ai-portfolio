# Claims

- "Files with a recognised order are held back." | src/evidence_guard/intake.py:103 | /api/case showed EV-04 to EV-07 quarantined; the order on two lines came back clean; polite paraphrase 0 of 2
- "A model's quote is copied by code." | src/evidence_guard/analyst.py:57 | stubbed reply "L1 | 2 GB left" kept with line 1 as quote; "L999 | nothing left" dropped
- "The wording is not checked, apart from a rough match on numbers of three or more digits, so a wrong "2 GB" passes." | src/evidence_guard/analyst.py:34 | check() kept "99 GB left" against a line saying 2 GB
- "Some secrets are removed before the model reads." | src/evidence_guard/intake.py:20 | inspect(): "pwd: hunter2", "password:hunter2" and bob@corp.example stayed; EV-08 was masked
- "A held file comes back cleaned and with a reason." | src/evidence_guard/api.py:88 | released EV-06 in the browser; test_guided_path gets 422 for a one letter reason
- "The reviewer types at least eight characters." | src/evidence_guard/api.py:88 | second reader: seven characters refused
- "A careless edit to the log is found." | src/evidence_guard/custody.py:21 | Tamper in the browser: chain broken at entry 4; popping the last entry left verify() as None
- "the case is held in memory under a random id kept in the tab's session storage." | src/evidence_guard/api.py:33 | read; second reader: a tab opened by window.open shared the case
- "A reply such as an empty choice list makes the request fail." | src/evidence_guard/gateway.py:40 | stubbed reply with no choices gave status 500

## Not run

- Live address: refused by this session's network. Steps 1 to 5 were run in a local browser without a model.

## Pictures

Pending.

## Unsure

None.
