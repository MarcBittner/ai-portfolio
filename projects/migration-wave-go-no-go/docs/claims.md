# Claims in the README and what backs them

- "3 of 9 workloads may go; 8 can, with 30 hours of work." | tests/test_planner.py:61 | pytest; by hand: Cloud 8 + 5, Identity 3 + 4, AppSec 4, Architecture 6 = 30
- "One more Network hour a week brings in `edi-gateway`." | tests/test_planner.py:69 | pytest; by hand: 12 h are needed, 5 h a week for two weeks give 10, 6 h a week give 12
- "All 7 agreed changes are now in the export, and 8 of 9 may go." | tests/test_api.py:55 | pytest, and the guided path pressed in a browser against the container
- "If a path needs two exceptions, it is blocked, even when both are valid." | tests/test_paths.py:51 | pytest
- "It needs an owner, must outlast the cutover and may run for 90 days at most." | src/wavegate/assess.py:102 | pytest: no owner, approved too late, expired a day early, 120 days long
- "The fixes are applied to a copy, and all rules run again." | src/wavegate/planner.py:196 | pytest: the recheck holds for six team sizes
- "The server refuses to sign on a plan." | src/wavegate/memo.py:24 | pytest: 409 with the reason
- "20 checks cover Cloud Run, GKE, virtual machines, firewalls, IAM, keys, storage, databases, perimeters, logs and scan results." | src/wavegate/rules.py:23 | counted the entries of RULES; each has a CIS or NIST reference
- "6 MB and 1,500 resources for each export." | src/wavegate/estate.py:8 | pytest: a body over 6 MB answers 413
- "The solver finds the best plan for up to 12 workloads that need work." | src/wavegate/planner.py:14 | pytest: 150 random cases against trying everything, and a search cut short says so
