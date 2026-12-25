# Claims

- "Loan balances are rebuilt from the ledger." | src/loandesk/rules.py:109 | live ledger and report; pytest 19 passed
- "Principal, interest and days past due come from replaying the ledger rows." | src/loandesk/rules.py:109 | read replay()
- "The limit: the tie-out figure on the report checks the arithmetic, not whether a payment row is right." | src/loandesk/views.py:66 | read report_rows()
- "Program settings are versioned." | src/loandesk/service.py:30 | live Program settings showed Version 1
- "Each decision records its version, and a later publish does not rewrite it." | src/loandesk/service.py:30 | read run_decision(); tests passed
- "The limit: the history is lost on a reset or restart." | start.sh:5 | read start.sh
- "The decision reads a fixed list of facts." | src/loandesk/rules.py:11 | read decide()
- "Age, sex and marital status are not on it, and a test checks that adding them changes nothing." | tests/test_rules.py:1 | pytest passed
- "Refusals happen on the server." | src/loandesk/service.py:27 | live refusals; local POSTs
- "It refuses a disclosure without self-certification, a disbursement dated too early and an eighth call attempt." | src/loandesk/service.py:20 | local: call after 7 got 409; live the other two
- "A repeated payment reference posts nothing." | src/loandesk/service.py:122 | live second press; local POST
- "The limit: dates are a fixed book date and the date you type, not a clock." | src/loandesk/service.py:19 | read BOOK_DATE

- "Each rule shows its evidence, with an approval for $18,000.00 and a disclosure." | src/loandesk/rules.py:35 | live walk: approved $18,000.00

## Not run

- `sh start.sh` on port 8080: run on another port with its own database path.
- The Docker image build.

## Pictures

Pending; a script adds them.

## Unsure

None.
