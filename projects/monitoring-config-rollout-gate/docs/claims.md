# Claims checked for the README

- "Settings are tested by what they do." | src/monconfig/scenarios.py:29 | live checkout-api: staging problem pages the production channel; after fixes filtered out
- "The standard depends on the service tier." | src/monconfig/standards.py:6 | read replay() expected page; pytest
- "A blocked request gets no change record." | src/monconfig/api.py:69 | pytest blocked export; read record()
- "Fixes leave the submitted request alone." | src/monconfig/standards.py:116 | live Apply all fixes; apply_fixes deep copies
- "Card pattern: 13 to 16 digits, joined directly or by single spaces or dashes, with no checksum." | src/monconfig/scenarios.py:17 | live: sample card leaks until the fix
- "Eight checks on zone, owner tag, severity routing, paging delay, channel, SLO target, masking and viewer access, with a Fix button on each failure" | src/monconfig/standards.py:103 | live page
- "The Onboarding queue says 4 of 6 services cannot roll out, and checkout-api is shown as blocked." | src/monconfig/data.py:43 | live page

- "A card number with other spacing can pass, as can one touching a letter or underscore." | src/monconfig/scenarios.py:17 | second reader: card4111111111111111 passed unmasked

## Not run
- none of the Try it steps were skipped.

## Pictures
- pending

## Unsure
- none
