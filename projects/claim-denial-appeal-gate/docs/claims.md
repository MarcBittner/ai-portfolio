# Claims

- "A blocked change cannot be approved through the app." | src/cdag/api.py:92 | live: risky change then Approve; curl 409 in tests
- "The approval request is refused when any check failed." | src/cdag/api.py:92 | tests/test_app.py blocked approval 409
- "It is blocked if it raises the disputed amount, turns automatic sending on or removes a person's review." | src/cdag/domain.py:116 | live risky change on each case: FAIL rows
- "An appeal that cites more documents than the number on file is blocked." | src/cdag/domain.py:72 | live scenario 0 findings
- "Four invented cases, with fields you can edit" | src/cdag/domain.py:31 | live page
- "The dollar limit for sending without a person is $500, and only with every required document." | src/cdag/domain.py:76 | read analyze()
- "An appeal above $0 with fewer than 5 days left and no person assigned is flagged." | src/cdag/domain.py:78 | live Deadline almost gone
- "So is one whose expected recovery is under $40, using a win rate per denial reason that is written in the code." | src/cdag/domain.py:80 | live Not worth appealing
- "Required documents: 2 for not medically necessary or out of network, 1 for duplicate charge or coding error." | src/cdag/domain.py:16 | read the table

## Not run

- none

## Pictures

pending

## Unsure

- none
