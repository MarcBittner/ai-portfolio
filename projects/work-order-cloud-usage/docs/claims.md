# Claims

- "Impact levels are compared by rank." | src/woreport/rules.py:97 | live walk step 2
- "A workload below its data's level is a violation, and one above it is flagged as costing more." | src/woreport/rules.py:112 | live walk: placement table
- "The limit: it is a flag, not a block." | src/woreport/rules.py:97 | read of placement()
- "Projections come from use so far." | src/woreport/rules.py:24 | read of project()
- "Cost and hours are scaled in a straight line from day 20 of 30." | src/woreport/data.py:4 | read of project() and constants
- "The plan check reads the resolved plan." | src/woreport/rules.py:128 | live walk step 3; pytest passed
- "It is a small rule set, and a clean result is not an assessment." | src/woreport/rules.py:144 | read of _check_resource
- "Your changes stay in the page." | src/woreport/api.py:14 | read of the page script and build()
- "They are sent with each request and the server does not keep them." | src/woreport/api.py:20 | read of build(): no stored state
- "**Cost assigned to a Work Order** rises from 85.4% to 98.2% and a Terraform block appears." | src/woreport/rules.py:71 | live walk step 1
- "1. On the `vm-gpu-training` row, pick WO-002 and press **Apply tags**." | src/woreport/data.py:45 | live walk step 1
- "**Below required impact level** drops from 1 to 0 and the projected cost goes up." | src/woreport/rules.py:97 | live walk step 2
- "3. In the plan text box, change `0.0.0.0/0` to the private range 10.8.0.0/16 and press **Check plan**." | src/woreport/data.py:68 | live walk step 3
- "**Open plan findings** drops from 5 to 4." | tests/test_api.py:14 | live walk step 3
- "Other resource types and service wildcards such as all S3 actions pass." | src/woreport/rules.py:157 | read: AC-6 matches only the exact action "*"
- "A pasted plan is sent to the server to be checked, and the code does not store it." | src/woreport/api.py:20 | read of build()

## Not run

- Nothing in Try it was skipped.

## Pictures

- Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
