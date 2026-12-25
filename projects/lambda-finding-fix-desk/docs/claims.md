# Claims

- "The score comes from a fixed sum, not from the model." | src/findfix/engine.py:15 | live F-01 showed 85 = 20 + 30 + 25 + 10
- "\"Fix verified\" is a test result." | src/findfix/engine.py:53 | live replay of F-01 showed Fix verified with the old code leaking
- "The model's note is checked." | src/findfix/engine.py:78 | live bad draft rejected; engine.check_note accepted "nothing to worry about" and "one million records"
- "The check reads code without running it." | src/findfix/guard.py:23 | guard.check returned nothing for a query passed through a second variable

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
