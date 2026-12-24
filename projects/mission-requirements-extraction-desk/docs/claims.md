# Claims

- "Its values are listed beside the fields and do not fill them in." | src/mreq/api.py:115 | pytest; live demo "Ask the model too" listed verified values and the fields stayed open
- "The quote must be in the named document, and it is checked against patterns for that field." | src/mreq/extract.py:79 | live demo, both fooling buttons rejected; pytest test_wrong_proposals_rejected
- "Limit: the model picks where the quote starts." | src/mreq/extract.py:89 | verify_claim with quote "power during calibration: 90 W." returned the claim as accepted
- "Conflicting, hedged, ranged and unstated numbers stay empty until an engineer enters a value and a reason of three characters or more." | src/mreq/extract.py:71 | live demo steps 1 and 2; pytest test_hedged_and_range_are_unclear
- "Sizing waits for all six fields." | src/mreq/api.py:53 | live demo: no sizing with 2 fields open, sizing after settling both
- "Six checks against three buses, once the fields are settled" | src/mreq/design.py:10 | live demo step 2 showed six checks per bus
- "Eval: 18 hand-labelled fields, four wrong proposals and one sizing case." | src/mreq/evaluate.py:13 | live demo eval table: 23/23
- "Some other replies make the request fail with an error." | src/mreq/model.py:45 | stub reply with a list as field name returned HTTP 500

## Not run

None. The Try it steps were done on the live address with a browser; the commands were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
