# Claims

- "A rule that is itself beaten cannot beat another." | src/lotreason/rules.py:83 | read the clingo program: "not beaten(W,L)"; live L-4108 showed R2 defeated by R3
- "A missing width measurement is unknown, not a pass." | src/lotreason/reason.py:55 | live: L-4104 reads Needs CD; pytest missing measurement
- "A solver searches a range of possible lots for clashes." | src/lotreason/check.py:22 | read domain; live Check the rule book found R4 and R5
- "Two engines are compared in a test." | tests/test_reasoner.py:62 | pytest
- "SQL is compiled from fixed parts." | src/lotreason/query.py:19 | live Run query showed parameters; pytest
- "The limit: it covers CD 20 to 40 nm, up to 500 particles and up to 48 hours of waiting." | src/lotreason/check.py:22 | read domain bounds (200 to 400 tenths of a nm)

## Not run
- Docker image: not built (no image builds on this machine).

## Pictures
pending (added by the program)

## Unsure
none
