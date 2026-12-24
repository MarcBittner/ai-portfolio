# Where each claim of the README can be checked

- "Masking keeps 64 eligible patients." | tests/test_api.py:38 | pytest; browser walk; recounted from the raw CSV files with a separate script that shares no code with the app: 236, 191, 167, 116, 109, 64
- "Keeping both notes back leaves 62." | tests/test_api.py:38 | pytest; browser walk with both notes kept back
- "It takes 2 working days instead of 5, but leaves 0 eligible patients and 139 it cannot tell." | tests/test_api.py:48 | pytest; browser walk. By hand: two edits of half a day and one day for the release make 2; the privacy officer takes 5
- "It stops: notes N1007 and N1008 still hold a misread surname and a split record number." | src/releasedesk/deid.py:171 | browser walk; pytest tests/test_api.py
- "Silence is not permission." | tests/test_desk.py:85 | pytest; a sample without a note clause stays on hold until wording is recorded
- "A limit that is signed but missing from the term sheet puts the delivery on hold." | tests/test_desk.py:200 | pytest; the test failed before the rule was added
- "A fix is checked like the original." | src/releasedesk/desk.py:745 | pytest tests/test_terraform.py; by hand for 30 days: 21 + 1 + 7 + 1 = 30
- ""Cannot tell" is not "no"." | src/releasedesk/feasibility.py:113 | pytest; six patients worked out on paper in tests/small.py
- "Two looks at each note." | src/releasedesk/deid.py:171 | pytest tests/test_text.py; 35 more spellings of dates, phones and names were tried, and those that still pass are in the README limits
- "Small groups stay hidden within one count." | src/releasedesk/feasibility.py:157 | each possible count with a limit of 4 for totals of 14 and 20: no hidden group could be worked out exactly; pytest
- "A server restart loses nothing; reloading the page starts over." | src/releasedesk/main.py:1 | container stopped under an open page, started again, work went on; page reloaded
- "2,000 rows per file and 3 MB per request." | src/releasedesk/sources.py:22 | pytest for the 3 MB; a file of 2000 rows was read and one of 2001 was refused by name
