# Claims

- "A proposed decision is rejected when it differs from the one computed from the four measures and the call count." | src/gate/domain.py:67 | pytest (15 passed); five bad proposals on the live page rejected
- "**Code works out the verdict.**" | src/gate/domain.py:67 | Run it on each case on the live page
- "**A thin sample is held.**" | src/gate/domain.py:68 | thin-sample case and the bad proposal Roll back on 90 calls
- "Below 400 calls, hold is the one decision that passes." | src/gate/domain.py:111 | bad proposal Roll back on 90 calls rejected: below 400
- "**The cited breaches are compared.**" | src/gate/domain.py:110 | read verify(); live rejection of a missing metric
- "The measures a proposal names are checked against the breaches the gate counts, and below 400 calls it counts none." | src/gate/domain.py:110 | read verify()
- "The limit: the gate looks at these four measures and no others." | src/gate/domain.py:15 | read SLO
- "**The next stage follows a ladder.**" | src/gate/domain.py:12 | bad proposal Promote 5% straight to 100% rejected
- "Below 100 percent, a promotion moves up one step of 1, 5, 25, 50 and 100." | src/gate/domain.py:12 | healthy case gives 5 to 25 on the live page
- "Five made-up trial reports, including a finished release with no change to propose" | src/gate/domain.py:35 | opened all five on the live page
- "Five wrong answers written by hand, to try against the checks" | src/gate/domain.py:134 | pressed all five on the live page
- "after 200 runs since a restart, new runs share one number and overwrite each other" | src/gate/api.py:60 | read by a second reader, reproduced: approve listed another case

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
