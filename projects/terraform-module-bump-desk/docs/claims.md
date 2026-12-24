# Claims in the README and what was run

- "As first planned, the module version destroys 25 live objects." | tests/test_sample.py:40 | counted without the app: 25 resource changes with `delete` in the six files under `sample/first`; test_sample.py::test_first_view
- "Press **Re-plan** three times, until all 6 units may apply." | tests/test_sample.py:59 | clicked through in the container at 1360 and 390 px; six folders hold a terragrunt.hcl
- "Terraform reports no changes to live objects." | tests/test_sample.py:78 | the recorded plan for the swapped keys has 0 to add, 0 to change, 0 to destroy
- "The app names the argument that forces it, finds the unit's input behind it, and offers to keep the live value." | tests/test_sample.py:87 | the second plan without the kept input still replaces the database; with it the unit is cleared
- "It holds a pairing that contradicts that use, also when the `moved` block was already in your code." | tests/test_false_clearance.py:47 | tried with the recorded swapped plan as the first plan: cleared before the fix, held after it
- "**A prediction does not clear a unit.**" | tests/test_gate.py:91 | right pairs without a second plan stay at Re-plan needed
- "The limit: a complete first plan that loses nothing and waits for no other unit is cleared as it is." | tests/test_false_clearance.py:75 | a failed, partial or state-dropping first plan is held, see the tests in the same file
- "It ends with 0 when each unit is cleared, else with 1, or 2 for a file it cannot read." | tests/test_false_clearance.py:95 | run on the sample folder (1), on a clean pair of units (0) and on a broken file (2)
- "**Limits:** the list of arguments that force a replacement is kept by hand for 33 AWS types." | src/bumpdesk/knowledge.py:24 | `len(KINDS)` is 33
- "Uploads stop at 6 MB, and at 10,000 comparisons in one unit." | src/bumpdesk/main.py:21, src/bumpdesk/match.py:14 | 6,000,001 bytes answer 413; 101 by 101 queues are refused, 100 by 100 pass
- "Attributes that Terraform marks as sensitive are not shown." | tests/test_gate.py:158 | a sensitive user name does not appear in the answer
