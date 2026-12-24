# What backs the numbers and strong words in the README

- "Nine apps want to go into production and there is room for three." | src/appintake/desk.py:219 | `tests/test_desk.py` checks the three taken; read on the screen after a reset
- "The form says tier 1, the code shows tier 3." | tests/test_desk.py:43 | pytest
- "The builder says 7 points are fixed." | src/appintake/samples/register.json:59 | counted the claims of the second version
- "The code confirms 2." | tests/test_desk.py:51 | pytest: REL-1 and OPS-1 hold, the other claims do not
- "All 5 claims hold." | src/appintake/samples/register.json:63 | pressed the button, read "The builder says 5 fixed. The code confirms 5."
- "The app drops to tier 2, joins the plan, and four other decisions move." | tests/test_desk.py:57 | pressed the button; the yellow box names five apps, one of them this app
- "The ten hours move to later, so **Clause finder** fits again." | src/appintake/policy.py:33 | pytest, `test_real_fixes_lower_the_tier_and_change_the_plan`
- "It follows values across files." | src/appintake/scan.py:3 | pytest, and small programs written to get past it; the ones that did were fixed and kept as tests
- "It gets the app's name and the findings, not the source." | src/appintake/note.py:98 | pytest, `test_the_model_never_sees_source_code_or_keys`. A finding can name a field, a file or a host
- "It works without a model, in plainer words." | src/appintake/note.py:104 | address unset, dead, hanging for 60 seconds, answering junk and answering a false approval: the fixed note came each time

Two sums by hand, with the values on the Rules page and in the intake form:

- Support reply drafter: 22 people x 2 hours x 46 weeks x $60 = $121,440. Less $3,600 to run, 5 x 12 x $110 = $6,600 support and (4 + 10 + 4) x $110 = $1,980 once, that is $109,260.
- 4 more security hours: Expense sorter ($57,290) in place of Clause finder ($15,930) is $41,360 more. The plan then uses 33 of 36 engineer hours and 22 of 24 support hours.
