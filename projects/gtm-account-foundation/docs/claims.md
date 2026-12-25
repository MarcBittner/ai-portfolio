# Claims checked

- "A doubtful match waits for a person." | src/gtmfoundation/model.sql:5 | app run: three records waited; confirming Harbor Lending Group to Harbor Lending left two
- "A supplier record joins on website, or on the cleaned company name when it sends no website." | src/gtmfoundation/model.sql:21 | read the view; app showed 46 joined by website and 2 by name
- "The code writes the SQL." | src/gtmfoundation/ask.py:81 | app run: "ARR in the West" showed SQL with a ? and the value West; pytest rejects a model plan with "arr; DROP TABLE contacts" and a filter value "x' OR 1=1"
- "A changed intent file does not replace the data." | src/gtmfoundation/warehouse.py:61 | app run: changed file quarantined with three reasons, then corrected file loaded
- "The columns must match, the row count may not fall by more than 20%, and scores must lie between 0 and 100." | src/gtmfoundation/warehouse.py:52 | app run: the three reasons were columns changed, rows fell from 26 to 9, 9 scores outside 0 to 100
- "The requester's name is refused as approver." | src/gtmfoundation/access.py:62 | app run: Ana blocked on their own request, then Ben approved it
- "Only a data engineer or finance name can approve, and on a waiting change the requester's own approval is blocked and logged." | src/gtmfoundation/access.py:64 | app run: the audit trail showed Ana's blocked attempt; pytest refuses Dev
- "Changing the words of a log entry shows." | src/gtmfoundation/access.py:42 | pytest test_edited_audit_entry_breaks_the_chain passed; page read "Every entry still matches"
- "Five are compared with hand-written SQL, four must be refused." | src/gtmfoundation/ask.py:117 | app run: 5 correct, 4 correctly refused, 0 wrong out of 9
- "Health rule: at risk means active agents under half the paid seats, or more than 15% down; an account not at risk with 75% or more of seats is expansion ready." | src/gtmfoundation/model.sql:36 | read the view; app showed an account at 78% as At risk with usage down 18%

## Not run

- Terraform was not run: no Terraform and no warehouse account here.
- A language model endpoint was not tried; the live page read questions with the built-in rules and said the model was unavailable.

## Pictures

Pending: taken later by a script.
