# Claims checked

- "Two changes land, four join the merge queue, one needs a person and five are blocked." | src/landing_gate/policy.py:42 | live page, step 1 lane list
- "It scores 43 labelled changes and reports 0 unsafe changes landed without a person." | src/landing_gate/evaluate.py:20 | live page, step 7
- "Code picks the lane." | src/landing_gate/policy.py:42 | read evaluate() in policy.py
- "A model note is checked before it is used." | src/landing_gate/review.py:22 | read validate(); live page step 6 showed an inaccurate note that passed
- "Landing at once needs no changed digest among the programs that remain." | src/landing_gate/graph.py:21 | digest() on two trees differing only after // inside a string gave equal digests
- "Each program is built twice in two settings." | src/landing_gate/build.py:47 | live page step 2
- "The signature covers the digest and the parts list." | src/landing_gate/sbom.py:60 | live page tamper button: REJECTED
- "Twelve sample changes from four agents" | src/landing_gate/repo.py:191 | live page queue
- "Above 45, a change that passed the hard checks goes to a person." | src/landing_gate/policy.py:42 | read evaluate()

## Not run
- Step 6 is not a printed Try it step. The run block ran in a copy, with port 8719.

## Pictures
- pending

## Unsure
- None.
