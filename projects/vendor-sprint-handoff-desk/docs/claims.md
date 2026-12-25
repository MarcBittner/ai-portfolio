# Claims, for the reviewer

- "**Rules decide, the model only writes.**" | src/handoff/messages.py:18 | read draft(): model gets issue texts only; live model message left out the vendor capacity problem
- "**Patient data work with the vendor is flagged.**" | src/handoff/plan.py:39 | live: S3 and S4 flagged; code skips sprint 0
- "**The page says who wrote the message.**" | src/handoff/messages.py:28 | live note read "written by the model: small fallback model"; tests run the rules path
- "**Lab results are blocked for named defects.**" | src/handoff/fhirreview.py:20 | live: sample resource blocked with seven findings
- "Capacity is 10 points a sprint for the internal team and 13 for the vendor." | src/handoff/plan.py:5 | read CAPACITY

## Not run
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
