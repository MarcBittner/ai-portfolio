# Claims checked

- "A model draft that fails a check is replaced." | src/gate/engine.py:64 | test_model_garbage_falls_back passed; engine.run sets chosen only when the checks pass
- "The limit: the checks are pattern matches, and \"Pay 50 dollars to keep it\" passes." | src/gate/domain.py:162 | domain.results on the approved case with that sentence: all passed
- "A changed date written like \"January 15, 2027\", or a changed amount like \"$300\", is blocked." | src/gate/domain.py:159 | test_reformatted_date_is_rejected and bad drafts wrong-amount, invented-deadline
- "A message with a rounded reading grade above 8.0, over 500 characters or with listed agency words is blocked." | src/gate/domain.py:181 | python -m gate.evaluate: plain 2/2
- "Its record says approved and also gives a denial reason." | src/gate/domain.py:52 | read the sample case; page step 4 showed no message
- "an extra request for something outside the sample document list passes" | src/gate/domain.py:167 | domain.results with "Send us your birth certificate" passed
- "\"You are sure to get it\" also passes." | src/gate/domain.py:65 | domain.results on the under-review case: all passed
- "the last 50 entries are shared by visitors, with no sign-in" | src/gate/api.py:159 | read the code

## Not run

- Try it on the live address: the network of this session refuses the host. All steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
