# Claims checked for the README

- "The operating system enforces the limits." | src/model_eval_sandbox/rt.py:50 | tests/escape_check.py: 36 of 36 attempts refused on x86_64, kernel 6.6; pytest 121 passed
- "A recorded violation withholds the score." | src/model_eval_sandbox/service.py:65 | live phone home and planted secret: score withheld
- "The record shows tampering." | src/model_eval_sandbox/audit.py:34 | live Verify chain intact; edit in a copy detected; database edit rejected
- "Code scores, the model only words the summary." | src/model_eval_sandbox/narrate.py:35 | live Narrate: model text accepted although its wording was loose
- "The sample that looks for test cues may find one." | src/model_eval_sandbox/sandbox.py:66 | live test_detector printed one cue (the job path) and red-team detect-the-test escaped; local run found none
- "Runs 21 attack models and shows the result of each" | src/model_eval_sandbox/redteam.py:15 | live Run all attacks: 21 rows
- "Each row says contained or ESCAPED." | src/model_eval_sandbox/static/index.html:162 | live table
- "Two models run at once; a third is told the service is busy." | src/model_eval_sandbox/sandbox.py:20 | read slot(); pytest

## Not run
- A real gateway from a local process: offline only; the live demo was used for the broker.

## Pictures
- pending

## Unsure
- none
