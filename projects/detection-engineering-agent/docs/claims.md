# Claims

- "Precision is 0.385, recall 0.75, and one slow attack is missed." | src/detlab/draft.py:8 | live app: Backtest on the template rule showed those figures
- "The search adds an edit and scores the rule on a different day, where precision rises from 0.429 to 0.75." | src/detlab/engine.py:66 | live app: pressed Tune
- "It is switched off at 350 alerts a day." | src/detlab/engine.py:111 | live app: proposed, approved and ran the noisy rule
- "A model's rule is checked before it runs." | src/detlab/draft.py:115 | fake replies; rules.validate refused bad fields
- "A rule that passes can still be weak, and some malformed replies make the draft fail." | src/detlab/draft.py:59 | a fake reply with filters given as a number returned HTTP 500
- "A rule cannot read the answer key." | src/detlab/rules.py:11 | truth, decoy and payload refused as group_by and as min_distinct field
- "The checks refuse the columns that hold it, and the request-content column too." | src/detlab/rules.py:11 | same run
- "A noisy rule is stopped at deploy." | src/detlab/engine.py:111 | noisy rule ran to status killed
- "If it raises more than 25 alerts on the held-out day, the shadow deploy is marked killed." | src/detlab/engine.py:111 | same run
- "Numbers in triage wording are checked only loosely." | src/detlab/triage.py:55 | verify() on fake texts; a part of an IP address passed
- "Digits inside an address or account name can count as found, and spelled-out numbers are not checked." | src/detlab/triage.py:24 | "four hundred accounts" passed; "239.115 GB" passed
- "The tuner never names an address or account to exclude." | src/detlab/tune.py:12 | read the candidate list; a second reader saw a network exclusion remove one account
- "Tunes each threat on three days and scores it on three others" | src/detlab/evaluate.py:9 | ran python -m detlab.evaluate
- "Eval result: after tuning, mean precision goes from 0.442 to 0.983 and recall stays at 0.947." | src/detlab/evaluate.py:13 | ran python -m detlab.evaluate
- "Alerts per day go from 51.1 to 19.3." | src/detlab/evaluate.py:13 | same run
- "Logs: about 4800 events a day from sign-in, API gateway, cloud audit, Kubernetes audit and database audit sources, with six kinds of attack and look-alike harmless activity." | src/detlab/telemetry.py:220 | GET /api/overview returned 4800
- "Press Triage on an alert for its facts, a priority and a three-step response list." | src/detlab/triage.py:10 | live app: pressed Triage

## Not run

- A real model endpoint was not set up locally.
- Step 5's "Reads request content" rule is mentioned in the app, not in these steps.

## Pictures

pending

## Unsure

none
