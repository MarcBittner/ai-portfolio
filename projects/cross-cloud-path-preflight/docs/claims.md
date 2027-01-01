# What backs the sentences of the README

Each line: the sentence, where the code or test is, what was run.

- "Below, Eligibility lookup during a call is open: the request arrives, but the reply to one of two zones turns into the acquired office." | tests/test_sample.py:52 | pytest, and worked out by hand from terraform/aws.tf: 10.60.64.0/20 lies inside 10.60.64.0/18, 10.60.16.0/20 does not
- "You get four edits as Terraform lines, two of them with another edit that would do as well." | tests/test_sample.py:91 | pytest, and the repair opened in the browser at 1360 and 390 px
- "The headline changes to No path on your list stands in the way, for all 12 paths." | tests/test_api.py:31 | pytest, and the button pressed in the browser
- "An old firewall rule lets the office servers in, so the repair needs one more edit." | tests/test_sample.py:98 | pytest, and the button pressed in the browser
- "Counts the right paths if you apply as it is, hold some changes back, or repair first" | tests/test_api.py:25 | pytest: 8, 10 and 12 of 12
- "Compares pairs of subnets on four ports" | src/pathcheck/check.py:12 | pytest tests/test_sample.py
- "The limit: one TCP port at a time, IPv4 only." | src/pathcheck/check.py:62 | pytest tests/test_api.py
- "The limit: 192 address pairs for each start, then it answers "Cannot tell"." | src/pathcheck/check.py:203 | read in the code: 48 times 4
- "The check then runs again on your whole list, and the first set that passes is shown, short sets first." | src/pathcheck/repair.py:357 | pytest tests/test_sample.py
- "The limit: it knows a fixed set of edits and searches for about four seconds." | src/pathcheck/repair.py:20 | read in the code
- "So does a route table, a security group or a parent firewall policy that is not in the plan, and a misspelled name." | tests/test_rules.py:257 | pytest: each was first shown to give a wrong answer, then corrected
- "The page drops each attribute that is not on a fixed list before it sends your plan." | web/src/strip.ts:16 | npm test
- "Limits: up to 60 paths and 4 MB per check." | src/pathcheck/check.py:10 | pytest tests/test_api.py
- "At ten times the size: the subnet comparison stops after three seconds and says so." | src/pathcheck/check.py:14 | read in the code
