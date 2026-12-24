# What was run to check the README

App run locally with `uvicorn tieout.api:app`, steps pressed in Chromium with a script. Tests: `pytest -q`, 7 passed. The model was a local stand-in server that returned text I chose.

The commands under Run it were run as printed in a fresh copy (Python 3.13): the tests passed and the page answered on port 8080.

- "On Tie-out, read Power BI Bookings ($445,600), NetSuite sales orders ($394,750) and Difference ($50,850)." | src/tieout/measures.py:101 | Read from the tiles of the page. 445,600 - 394,750 = 50,850
- "Shows three reports that all say "Bookings" with three numbers, and the agreed definition of each metric" | tests/test_tieout.py:29 | Opened the tab: $445,600, $409,000, $452,600
- "Checks that a regional manager sees only their own region's total" | src/tieout/catalog.py:40 | Pass with the filter; Fail without it ($409,000 seen, $135,600 expected)
- "The numbers do not come from the model." | src/tieout/note.py:38 | Read draft: it gets a finished tie-out and returns text only
- "Code reads the digits right after each dollar sign." | src/tieout/note.py:31 | Read; a stand-in reply with "$ 5", a space in between, was accepted
- "A draft is thrown away if they are not a figure from the tie-out, or if the difference is missing." | src/tieout/note.py:33 | Stand-in replies: "$5" added: rejected. Difference missing: rejected
- "The check ignores cents and words after the number: "$50,850.99" and "$394,750 million" passed." | src/tieout/note.py:31 | Stand-in replies with each: both accepted
- "It also misses numbers without a dollar sign and wrong wording." | src/tieout/note.py:31 | Stand-in reply "from 7 deals worth 99 dollars": accepted
- "The page says who wrote the note." | src/tieout/static/app.js:54 | Page without a gateway: "Plain template: no language model is reachable"
- "If the gateway is missing or answers with an error, or the draft fails the check, a plain template is shown with the reason." | src/tieout/note.py:41 | No gateway, stand-in answering HTTP 500, and a draft with "$5": template with a reason each time
- "A gateway reply with `null` as its text is not handled: the request ends in an error and no template appears." | src/tieout/note.py:43 | Stand-in reply with `content: null`, posted to /api/note: AttributeError, HTTP 500
- "The verdict comes from rules." | src/tieout/measures.py:114 | Read tie_out; the model is not involved
- "With this data, only one of the 16 rule choices gives "Ready to publish": the one with all four rules ticked." | src/tieout/measures.py:114 | Looped over the 16 subsets of the four rules: can_publish is true for the full set only
- "The difference is fully accounted for." | tests/test_tieout.py:12 | pytest. Also changed one deal to Lost and one order by a cent: still 0 unexplained; the lost deal's order was filed under the month difference

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.
- A real language model: none was configured.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
