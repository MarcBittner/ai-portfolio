# Claims

- "One rule judges each bid run." | src/bidinfra/engine.py:28 | ran the three checks in the app; all change the same Bid deadlines table through slack and assess
- "A run needs one unbroken healthy stretch, at least as long as the run, between data ready and deadline." | src/bidinfra/engine.py:28 | tests/test_engine.py slack cases passed; EKS upgrade 09:00 left East at -5 min, Missed
- "The change check, the failure view and the plan all call the same function for it." | src/bidinfra/engine.py:114 | read: app.py result() and misses_per_failure both call engine.assess
- "The limit: the plan scores the GitHub project differently, as a quarter of a Dagster outage." | src/bidinfra/engine.py:121 | read score(); ran engine.score on the GitHub project, removed 0.27
- "Dependencies are followed all the way down." | src/bidinfra/engine.py:19 | engine.bid_uses(bid, "network") was True for all five runs
- "A network change reaches all five bid runs, though no run names the network." | src/bidinfra/data.py:17 | read the needs lists of BIDS; printed bid_uses for network
- "A changed Terraform resource whose type matches no rule is listed for hand review, and the answer is not \"safe\"." | src/bidinfra/engine.py:104 | pasted an aws_iam_role update: "Needs a person to look", listed under Not mapped
- "The limit: most rules match only the start of the type name, so a Route 53 record is counted as a network route." | src/bidinfra/engine.py:80 | pasted an aws_route53_record update: network unavailable 09:00 to 09:10
- "The order is missed bids avoided a year per engineer week." | src/bidinfra/engine.py:127 | pressed Build plan with 10; table ordered 0.302, 0.292, 0.164, 0.135, 0.125, 0.062, 0.013
- "The memo gives the cost of each project it picks, but not of those that wait." | src/bidinfra/engine.py:139 | read the memo printed by Build plan
- "Two bid runs are missed, and the earliest safe start is 12:15." | src/bidinfra/engine.py:50 | Try it step 1 in Chromium: "2 bid run(s)", "Earliest safe start today: 12:15"
- "At 09:00 one bid run is missed." | src/bidinfra/data.py:49 | Try it step 2 in Chromium: "1 bid run(s)"
- "Safe start: the search moves in 15-minute steps from the time you asked, within the same day, and stops at the first time where each bid run is on time." | src/bidinfra/engine.py:55 | read safe_start; step 1 gave 12:15
- "Input limits: a pasted plan is capped at 200,000 characters, and the quarter plan takes 0 to 52 weeks." | src/bidinfra/app.py:23 | a 200,001 character plan answered 422; weeks=53 answered 422

## Checks run

- pytest: 12 passed. Run it commands run in a scratch copy of the folder, with uvicorn on another port.
- Try it steps 1 to 4 done in Chromium against a local server.
- A plan of only unmapped resources showed "No safe start is left today."

## Not run

- The live demo: this session's network does not allow the address. The steps were done on the same code run locally.
- The Dockerfile.

## Pictures

pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

none
