# Claims in the README and what backs them

- "A refresh stops before it wipes out hand work." | src/refreshdesk/ops.py:109 | tests/test_ops.py; clicked through: refused with "Validation rule: Onset date"
- "Masking is checked after it runs." | src/refreshdesk/ops.py:123 | tests/test_ops.py; broke the masking on purpose: stopped with "Masking left 4 production identifiers", and what was copied before that stayed
- "A sign-in fix gives only what the work needs." | src/refreshdesk/ops.py:80 | tests/test_ops.py; sent a code that was not open, and production as the target: both refused
- "The author is refused as approver." | src/refreshdesk/ops.py:195 | tests/test_ops.py; clicked through with R. Okafor: blocked, and the blocked try is in the evidence list

## Not run

- Try it on the live address: this machine's network refuses it. The steps were clicked through on a local copy.
- The example workflow: it is not set up to run in this repository. The tests run its commands through the command line.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the Environments tab after a reset, with the three cards and the unmasked case records.
- `docs/after.webp`: the Release tab after step 4 with R. Okafor chosen, showing the block message and the failed check.
