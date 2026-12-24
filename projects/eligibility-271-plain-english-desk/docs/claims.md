# Claims

- "A proposal whose coverage status, plan shares, deductible left or yearly maximum left differs from the coded lines is rejected." | src/gate/domain.py:132 | pytest (17 passed); five bad proposals rejected on the live page
- "**The figures are read again by code.**" | src/gate/domain.py:58 | Run it on the cases on the live page
- "**A missing amount stays empty.**" | src/gate/domain.py:84 | the remaining-maximum case on the live page
- "**The patient share is turned around.**" | src/gate/domain.py:80 | the inverted-percent case on the live page: 60% basic
- "The reply states what the patient pays, and code reports 100 percent minus that as the plan's share." | src/gate/domain.py:80 | same
- "Five made-up replies from an insurer" | src/gate/domain.py:35 | opened all five on the live page
- "Five wrong answers written by hand, to try against the checks" | src/gate/domain.py:167 | pressed all five on the live page
- "The plan pays 100, 80 and 50 percent for preventive, basic and major work, and the patient quote for a filling is about $56.00." | src/gate/domain.py:144 | Run it on the live page
- "an example $200 filling, deductible first, then the basic share, held to the yearly maximum left." | src/gate/domain.py:144 | read estimate()
- "after 200 runs since a restart, new runs share one number and overwrite each other" | src/gate/api.py:60 | read by a second reader on the same service code: approve listed another case

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
