# Claims

- "Threats are written as requests." | src/imgauthz/gate.py:49 | ran the gate on main and four unsafe changes
- "Each entry lists calls that should be refused or allowed, and the gate runs them." | src/imgauthz/gate.py:49 | gate log showed 17 checks
- "The limit: only the listed calls are tried." | src/imgauthz/gate.py:49 | read the loop over must_refuse and must_allow
- "A fix has to keep real users working." | src/imgauthz/gate.py:54 | pytest test_every_route_has_a_legitimate_request and fixed runs
- "Each entry also has a call that should succeed." | src/imgauthz/threats.py:4 | same test; search has one allowed call
- "The limit: other legitimate uses are not checked." | src/imgauthz/threats.py:4 | read the threat model
- "A new route needs a threat model entry." | src/imgauthz/gate.py:45 | ran --pr bulk-download: failed
- "Without one the build fails, and no call is sent to that route." | src/imgauthz/gate.py:45 | same run; the branch continues before sending
- "The limit: a removed route passes silently." | src/imgauthz/gate.py:42 | read: the loop walks routes, not the threat model; removed a route in a scratch run
- "The model does not decide the build." | src/imgauthz/gate.py:1 | ran the gate with no gateway
- "The limit: the model can still write a wrong comment, and the check on it is narrow." | src/imgauthz/review.py:29 | check_comment accepted a sentence telling the developer to ignore the failure and merge
- "Sample changes: six, four unsafe and two safe." | src/imgauthz/pulls.py:102 | counted PULLS
- "The gate blocks the four unsafe ones." | src/imgauthz/gate.py:80 | pressed the score button: 4 of 4, 0 of 2
- "The diff scan blocks three of them and one safe change." | src/imgauthz/gate.py:74 | pressed the score button: 3 of 4, 1 of 2
- "What counts as refused: a refusal, a not-found error, or one of four common Python errors such as a missing key." | src/imgauthz/gate.py:35 | read the except clauses

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available.
- The sample CI workflow: not run in a pipeline.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
