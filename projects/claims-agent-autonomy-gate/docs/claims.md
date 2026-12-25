# Claims behind the README

- "Code recomputes the decision, the rule ids and the payable amount." | src/gate/domain.py:93 | engine.run with a fake gateway: a windshield proposal that agreed was accepted; on the live page the small model proposed request_info for windshield and was rejected.
- "A proposal that denies the claim or pays over $2,500 is rejected." | src/gate/domain.py:91 | fake gateway reply with decision deny was rejected; the "Pay $7,200 alone" button on the live page answered REJECTED; all six bad proposals are rejected by `python -m gate.evaluate`.
- "A text reply with no JSON object in it falls back to the rules." | src/gate/engine.py:63 | fake gateway replies "[1]", "{bad}" and an offline tier all fell back; a reply with rules set to 5 raised TypeError.
- "The paid claim number gets no proposal, and the model is not asked." | src/gate/engine.py:40 | run of "Duplicate of a paid claim" on the live page showed "No change proposed."; engine.run returns before the model call.

## Not run
- "Ask the model first" was run on the live page only, not against a local gateway other than the fake one in tests/gw.py.

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
