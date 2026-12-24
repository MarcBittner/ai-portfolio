# What backs the README

Sentence, where it is in the code, what was run.

- "Read the headline: promise 5 of the 7, and fix `int_sessions` and `sync_crm` first." | tests/test_api.py:44 | pytest; read on the page at 1360 and 390 px
- "The last night shows that table was only waiting: `int_sessions` took 176 minutes instead of 39." | src/sprintdesk/sample/task_instances.csv:911 | by hand: 02:34:52 to 05:30:49 is 175.95 minutes; pressed the button and read the same on the page
- "The yellow note says what it costs: P3 and P5 drop out, P4 comes in, and repairs take 40 h instead of 22 h." | tests/test_api.py:48 | set F1 to Leave out in a browser and read the note
- "The same work stays in the plan." | src/sprintdesk/static/app.js:77 | clicked Ruth's Monday in a browser
- "Click her Tuesday too: P5 and P7 drop out and P4 takes their place." | src/sprintdesk/planner.py:334 | clicked Ruth's Tuesday in a browser
- "Ten days for each person, repair hours striped." | src/sprintdesk/planner.py:10 | counted the columns on the page
- "Limit: with fewer than three tickets for a skill it uses the whole list." | src/sprintdesk/inputs.py:192 | read the code; the whole list also needs three tickets, else no correction
- "Limit: this needs four weeks of runs." | src/sprintdesk/service.py:108 | pytest with two weeks of runs: no bad-sprint claim on the page or in the message
- "The server does not store them." | src/sprintdesk/main.py:89 | pytest: only the untouched sample plan is remembered
- "**Limits on files:** daily loads only, 20,000 rows for each CSV and 4 MB together." | src/sprintdesk/inputs.py:11 | pytest for the size; 18,780 rows answered in 6 s inside 256 MB
- "A test compares it with trying every owner and every order on 60 random small sprints." | tests/test_planner.py:112 | pytest
- "**Data:** 42 nights generated from a fixed seed by `make_sample.py`." | src/sprintdesk/make_sample.py:11 | pytest compares the generated files with the ones in the folder
