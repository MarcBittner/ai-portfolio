# Claims checked for README.md

- "Code picks the offer." | src/recoveryagent/agent.py:130 | live chat for Dana: offers matched the ranked table; a disputed account's draft was reworded to a different sentence
- "Dollar figures are checked." | src/recoveryagent/guard.py:24 | scripted wrong reply on the live page was blocked; guard.check on "9999 dollars" raised no amount fault
- "Risky phrases are blocked." | src/recoveryagent/guard.py:7 | guard.check passed "we take you to court"
- "a message with "accept" or "deal" that no earlier rule catches counts as a yes." | src/recoveryagent/intent.py:22 | live POST "I do not accept" after options returned create_plan
- "The demo clock is fixed." | src/recoveryagent/accounts.py:6 | read
- "a cap of 7 calls in 7 days" | src/recoveryagent/policy.py:4 | live Omar card excluded calls

## Not run

- Docker image build.
- `evaluate --gate` from the command line (the Eval tab was read on the live site).

## Pictures

Pending.

## Unsure

None.
