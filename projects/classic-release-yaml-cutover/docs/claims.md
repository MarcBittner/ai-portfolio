# What was run to check the README

- "The banner reads "7 of 11 comparisons differ"." | tests/test_rules.py:21 | By hand: approval lost changes 3 rows (nobody approved, self-approval, late approval); the gate, queue, branch filter and variable groups change 1 each. 3 + 4 = 7. The same in the browser
- "It is refused, and the banner lists the seven differences." | tests/test_api.py:11 | pytest, and pressed in the browser
- "The file now has the branch conditions, queue rules and secret scope, but 5 comparisons still differ." | tests/test_rules.py:28 | By hand: the file restores the branch filter and the variable groups, 7 - 2 = 5. The same in the browser
- "Eleven comparisons, stage by stage, with the differences marked" | src/releasecutover/rehearse.py:17 | Counted the entries of the list and the rows on the page
- "Nothing connects to Azure DevOps." | src/releasecutover/api.py:15 | Read the imports: no HTTP client in src
- "What has to be set on each environment, because the file does not hold it" | src/releasecutover/convert.py:72 | Pressed 3. Set environment checks and read the three boxes
- "It compares behaviour, not text." | src/releasecutover/rehearse.py:205 | Reordered keys and renamed display text pass; a changed condition does not
- "A setting it does not know stops the cutover." | src/releasecutover/rehearse.py:60 | 16 edits in tests/test_edits.py, such as enabled: false, schedules and job variables, each answer 422
- "It plays the comparisons again when you press the button." | src/releasecutover/api.py:115 | Edited the YAML and pressed 4. Cut over without Rehearse: refused
- "one deployment job per stage, `runOnce`, task steps, variable groups, and branch conditions of the form shown" | src/releasecutover/rehearse.py:136 | tests/test_rules.py and tests/test_edits.py
- "there is no database." | src/releasecutover/api.py:15 | Restarted the container: the same first page, nothing kept
