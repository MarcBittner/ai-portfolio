# Claims, for the reviewer

- "**Code decides, the model writes.**" | src/rendergate/gate.py:20 | 16 tests pass; live update was labelled as written by a model
- "**A safety failure cannot be overridden.**" | src/rendergate/api.py:87 | live: "Refused: the safety gate cannot be overridden."
- "**Other overrides need a written reason.**" | src/rendergate/api.py:90 | read decide()
- "After four failures in a row a breaker skips the new model and tries again after twelve jobs." | src/rendergate/pipeline.py:10 | read BREAKER_TRIPS and BREAKER_PROBE
- "Scores the rules against how each sample was built" | src/rendergate/evaluate.py:16 | ran run(): 720 of 720 verdicts
- "**GPU pool runs short**: over 12% of jobs fall back to a hosted provider" | src/rendergate/gate.py:11 | live: 58% to 60% fell back

## Not run
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
