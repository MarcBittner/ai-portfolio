# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium.

- "The box at the top says that 7 bills due within 48 hours are stuck, with the unpaid sum and the late fees." | src/billdesk/world.py:164 | after a reset: "7 bills due within 48 hours are stuck", $104,410 unpaid, $1,566 in late fees
- "The top box turns green, and Pay drops from page to ticket." | src/billdesk/slo.py:6 | Take command, then Fail over: "No bill due within 48 hours is stuck", Pay marked ticket
- "The incident joins the Incident record, and the mean time to recover goes from 135 to 131 minutes." | src/billdesk/world.py:168 | before 135 min, after resolving 131 min
- "The shift moves away from the one marked overloaded." | src/billdesk/world.py:140 | pressed it on the third row: that engineer is on call, the overloaded one is not
- "Bills at risk come first." | src/billdesk/static/index.html:40 | the risk box is the first part of the page under the title
- "In the sample, a stuck bill with a shutoff notice due in 50 hours is not in that count." | src/billdesk/world.py:63 | the table shows B-4107 stuck, shutoff notice, 50 h; the count is 7 while 9 bills are stuck
- "An alert needs two time windows." | src/billdesk/slo.py:25 | after the fix the 6 hour burn was still 13.1 but the page alert ended; test_page_needs_both_windows
- "The fix waits for a named commander." | src/billdesk/world.py:113 | posted the runbook without a commander: 409; posted the overloaded engineer, whom the page hides from the list, as commander: accepted
- "Limit: there is no sign-in, so anyone can pick any name in the list." | src/billdesk/static/index.html:80 | the list offered four of the five engineers, without the overloaded one; the request carries a name only
- "An incident closes with a cause, an action, an owner and a date." | src/billdesk/world.py:133 | empty fields: "A postmortem needs: root cause, follow-up action, owner."; the date is filled in beforehand; the text "soon" as a date was accepted by the server, which is the limit
- "Tired engineers do not get the night shift." | src/billdesk/world.py:144 | tried to give the shift back to the overloaded engineer: 409; that engineer is on call after a reset, which is the limit
- "**Rules:** the YAML holds 12 alert rules, three for each of the four stages, made from the targets the page uses." | src/billdesk/slo.py:33 | counted 12 alerts in /rules.yaml; test_rules_are_valid_yaml_with_one_rule_per_stage_and_window

pytest: 6 passed.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.
- The YAML was not loaded into Prometheus; the test only parses it.

## Pictures

Pending. Suggested: main.webp is the top of the page after a reset; after.webp is the page after step 3.

## Unsure

None.
