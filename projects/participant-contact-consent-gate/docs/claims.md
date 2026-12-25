# Claims

- "The model proposes, the code decides." | src/gate/domain.py:80 | tests with a stand-in gateway; live app rejected a model answer naming several rules
- "A model answer is accepted when its decision and rule match what the code works out from the case and it carries a short summary." | src/gate/domain.py:91 | verify read; bad proposals rejected in pytest and on the live app
- "Unproven consent means no." | src/gate/domain.py:59 | test_fail_closed_on_unknown_consent passed
- "The rules run in a fixed order." | src/gate/domain.py:57 | test_truth_rules passed, including the several-problems case
- "The daily limit makes a request wait." | src/gate/domain.py:67 | test_truth_rules passed; daily-limit case
- "Contacting someone exactly 30 days after the last contact is allowed; 29 days is refused." | src/gate/domain.py:65 | exactly-at-cooldown case gives allow in pytest; comparison read

## Not run
- none of the Try it steps: walked on the live address on 12-24

## Pictures
pending

## Unsure
none
