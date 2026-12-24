# Claims

- "Findings, deadlines and statuses come from code and ten threat rules in a JSON file." | src/drft/review.py:19 | read the only model call, in api.py; pytest
- "It must cite at least one id in the form [F-001], cite only findings that were open when you asked, and contain no digits 0 to 9 outside those ids." | src/drft/api.py:137 | pytest test_note_checker; live demo note passed the check
- "Limit: a number written in words, or a wrong statement about a finding, passes." | src/drft/api.py:137 | verify_note("Fix [F-002] first; seven others are fine.") returned True
- "A proposed close or acceptance runs through the function a person's action uses, then the finding is put back." | src/drft/tracker.py:108 | pytest test_agent_proposals_never_change_state
- "Limit: the five proposals are written in the code." | src/drft/api.py:18 | live demo: four refused, one queued
- "A high risk can be accepted only under the name of the head of security." | src/drft/tracker.py:9 | pytest test_high_risk_acceptance_rules; "  Head Of Security " was accepted
- "It also needs a reason of 20 characters or more and an end within 90 days." | src/drft/tracker.py:69 | same test; live demo year-long proposal refused
- "Limit: it is a pattern match, so for the crawler, "A worker fetches the URL. We have no egress proxy." also passes." | src/drft/tracker.py:52 | retest F-001 with "A worker fetches the URL. We have no egress proxy.": verified
- "Rejected text is still shown, marked rejected." | src/drft/static/index.html:102 | read the note handler: it appends the text and then "Rejected"
- "Gap detection scored on ten labelled designs" | src/drft/evaluation.py:11 | python -m drft.evaluation
- "A gap is a trigger sentence with no control sentence for that threat." | src/drft/review.py:19 | read review(); pytest test_fixed_design_has_no_gaps

- "Ten sample designs or your own text." | src/drft/api.py:13 | second reader opened the dropdown: ten options

## Not run

None. The Try it steps were done on the live address with a browser; the commands were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
