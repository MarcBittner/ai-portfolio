# Claims checked for biotech-filing-alert-desk

- "The 22 bundled items arrive in date order, and two of them fold into earlier ones." | src/bioalert/api.py:61 | local run: table read 20 shown, 2 duplicates folded
- "Rules decide the company, the fields, the event and the severity." | src/bioalert/pipeline.py:191 | tests passed; model call is separate in enrich.py
- "With a model gateway set, the model only writes a note and may suggest an event type, which is shown and not applied." | src/bioalert/enrich.py:8 | tests passed
- ""The clinical hold has not been lifted" is rated medium, the same as a lifted hold." | src/bioalert/pipeline.py:131 | process() on the sentence with a company name
- "If the text has no other known name or ticker, the app abstains and lists the candidates." | src/bioalert/pipeline.py:72 | the Calder item abstained; "Calder and Orrin Cardio" resolved to Orrin
- "It needs the same company, dates a few days apart at most, and 60% overlap between the longer words." | src/bioalert/pipeline.py:218 | read; longer means four characters or more; the date window is in src/bioalert/pipeline.py:217
- "a report with a changed p-value can be folded into the older one." | src/bioalert/pipeline.py:218 | run() on two such items folded the second
- ""has not yet met its primary endpoint" is read as met." | src/bioalert/pipeline.py:30 | process() returned outcome met
- "pasted text is at most 4000 characters." | src/bioalert/api.py:92 | read; tests passed
- "the bundled items are processed at start and held in memory." | src/bioalert/store.py:7 | read
- "Evaluation: it scores 22 hand-written items and six note checks." | src/bioalert/evaluate.py:1 | run_eval() and data.py counted
- "Numbers written as words pass too." | src/bioalert/llm.py:34 | grounded("Ninety percent fell", "x") was true
- "With a gateway set and the model box ticked, Write analyst note sends up to 900 characters of a bundled item, and a visitor address taken from the request, to the gateway." | src/bioalert/enrich.py:11 | read with api.py and llm.py
- "Process it does not call the gateway." | src/bioalert/api.py:92 | read
- "Each is listed once at most." | src/bioalert/pipeline.py:110 | read; second reader ran both outcomes in one text
- "A template replaces a note that fails." | src/bioalert/enrich.py:11 | tests passed
- "The limit: in "Zephyr Newco signed a license agreement with Orrin Cardio", the subject is Orrin Cardio." | src/bioalert/pipeline.py:80 | process() on that sentence
- "The limit: runs of digits are compared one by one, so "p=0.412" passes for an item with "n=412" and "p=0.003"." | src/bioalert/llm.py:34 | grounded() on these strings

## Not run

- There is no live demo. The Try it steps were run in a browser on a local server without a model gateway.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
