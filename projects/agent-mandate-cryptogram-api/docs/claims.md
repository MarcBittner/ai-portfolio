# Claims

- "The agent only proposes." | src/mandate_api/core.py:115 | live steps 2 and 3
- "A code is bound to one purchase." | src/mandate_api/core.py:182 | live step 5: three declines
- "A retry does not buy twice." | src/mandate_api/core.py:115 | read create_intent; ./run.sh test 11 passed
- "Card masking is a pattern." | src/mandate_api/telemetry.py:9 | read scrub()
- "The demo does not identify callers." | src/mandate_api/api.py:174 | read /demo/device
- "Six mandate checks pass and the simulated network authorizes the purchase." | src/mandate_api/core.py:115 | live step 2
- "It covers the purchase, merchant, amount and expiry, expires after about two minutes and is accepted once by the simulated network." | src/mandate_api/core.py:21 | live step 5
- "Runs 16 attempts in five classes" | src/mandate_api/evaluate.py:1 | ./run.sh eval: gate pass

## Not run
- Try it was run on the live page

## Pictures
- pending, added by the picture program
