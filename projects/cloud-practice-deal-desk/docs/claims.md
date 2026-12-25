# README claims

- "The design review is plain rules, not a model." | src/dealdesk/review.py:30 | read review(); no model call in it
- "The limit: the rules match text patterns, so an open port written as a separate ingress rule resource is not caught." | src/dealdesk/review.py:56 | reviewed such a design open to 0.0.0.0/0 on port 22: no finding
- "A model draft is checked before it is shown." | src/dealdesk/ai.py:13 | test_summary_check_rejects_invented_claims passed; a draft with no price or client was replaced
- "A draft saying 18 weeks passes where 8 is meant, as does a promise to halve costs." | src/dealdesk/ai.py:13 | fed such drafts to summary(): shown as the model text
- "The screen says where the summary came from." | src/dealdesk/index.html:100 | read on the live demo: model label and check result under the text
- "The server holds back a proposal with an open blocker or an empty role." | src/dealdesk/practice.py:120 | test_proposal_waits_for_review_and_staffing_then_sends passed: send returned 409
- "An assignment beyond an architect's free hours is refused." | src/dealdesk/practice.py:101 | test_over_capacity_is_refused_and_shown_as_hiring_gap passed
- "It lists 11 standards in [review.py](src/dealdesk/review.py): 7 blockers and 4 warnings." | src/dealdesk/review.py:6 | counted STANDARDS

## Not run

- `docker build`: the README gives no command for it.
- A live model call from a local copy: the model path was seen on the live demo, and the checks were run with a stand-in reply.

## Pictures

Pending. Not taken in this batch.

## Unsure

Nothing.
