# Claims

- "Code decides what counts as a crash." | src/tcfuzz/target.py:67 | python -m tcfuzz.evaluate: 0 false alarms, 10/10 reproducers replay
- "The gate never uses the model's plan." | src/tcfuzz/gate.py:13 | read gate.py: campaign() is called with no focus; live plan was "Discarded" and verdict unchanged
- "The same release gives the same crashes." | src/tcfuzz/fuzzer.py:11 | pytest test_campaign_is_deterministic
- "The gate's fuzzer starts from a fixed seed and a fixed budget of 6000 test cases." | src/tcfuzz/fuzzer.py:11 | live: 6000 test cases shown in the evaluation
- "The evaluation exits with an error if a planted defect is missed, a release without it is flagged, or a recipe does not replay." | src/tcfuzz/evaluate.py:28 | python -m tcfuzz.evaluate rc=0

## Not run

- Step 2 was checked by reading the chains on the live page. All other steps were run on the live address on 2026-12-25.

## Pictures

pending

## Unsure

none
