# Claims

- "A proposal whose location, node count, monthly cost, saving or recommendation differs is rejected." | src/gate/domain.py:76 | pytest (16 passed); five bad proposals rejected on the live page
- "**Code recomputes the plan.**" | src/gate/domain.py:42 | Run it on all four cases on the live page
- "**On-premises data stays on premises.**" | src/gate/domain.py:76 | bad proposal Put regulated data in the cloud rejected on the live page
- "For a case marked on-premises only, a proposal to use a cloud account is rejected." | src/gate/domain.py:76 | same
- "**The plan keeps at least 3 query nodes.**" | src/gate/domain.py:77 | bad proposal Size to the load and ignore availability rejected
- "**Self-hosting needs a 50% saving, after rounding.**" | src/gate/domain.py:23 | 6% and -406% cases gave stay_saas on the live page
- "When the rounded saving is lower, the computed answer is to stay with the hosted service." | src/gate/domain.py:42 | same
- "Four made-up workloads" | src/gate/domain.py:33 | opened all four on the live page
- "Five wrong answers written by hand, to try against the checks" | src/gate/domain.py:99 | pressed all five on the live page
- "It proposes 5 query nodes on premises and self-hosting, at $3,180 a month against $8,160." | src/gate/domain.py:42 | Run it on the live page
- "The saving is 6%, so the answer is to stay with the hosted service." | src/gate/domain.py:42 | Run it on the live page
- "after 200 runs since a restart, new runs share one number and overwrite each other" | src/gate/api.py:60 | read by a second reader on the same service code: approve listed another case

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
