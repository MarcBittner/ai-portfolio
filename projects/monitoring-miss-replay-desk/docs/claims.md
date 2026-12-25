# Claims checked for the README

- "A replay decides, not the model." | src/monitoring_miss/engine.py:98 | local page: 100 for 1 min rejected; pytest rejected-model-rule tests
- "A proposed alarm is accepted only if it fires before customers are affected and stays silent on a quiet day." | src/monitoring_miss/engine.py:98 | POST /api/grade with an unknown metric and a noisy rule: both rejected
- "The model does not work out the threshold." | src/monitoring_miss/propose.py:32 | read parse(); pytest good and loose model rules
- "A miss has a type." | src/monitoring_miss/engine.py:116 | local Find the blind spots: blind and loose rows
- "Code writes the postmortem's facts." | src/monitoring_miss/narrative.py:32 | pytest closing sentence with a digit is dropped; read write()
- "Four generated incidents: connection pool exhaustion, replica lag, a pod restart loop and Lambda throttling" | src/monitoring_miss/scenarios.py:28 | local page: four options in the incident list
- "A signal that moved and has no alarm is blind." | src/monitoring_miss/engine.py:115 | local page: connections row is blind
- "Press **Ask the model to propose one**. Without a gateway, the page says it used the code's rule: connections above 161 for 3 minutes, firing at minute 63." | src/monitoring_miss/propose.py:45 | local page
- "a threshold of 100 and 1 minute" | src/monitoring_miss/engine.py:97 | local page: rejected, 1 false alarm
- "40 minutes before customers were affected" | src/monitoring_miss/engine.py:121 | local page: minute 60, impact at minute 100
- "Scores the method on 10 generated incidents of each class, plus 10 quiet days" | src/monitoring_miss/evaluate.py:11 | ./run.sh eval: n = 10 in each row, gate PASS

- "Customers were affected from minute 100, none of the three alarms fired, and a customer ticket arrived at minute 131." | src/monitoring_miss/scenarios.py:108 | local page Replay existing alarms: 100, never, 131

- "its threshold is the larger of 1.15 times the quiet-day maximum and a margin over the first 45 minutes of the incident, then rounded." | src/monitoring_miss/engine.py:74 | read synthesize()

## Not run
- Live demo: there is none (both likely addresses answer 404).
- A model proposal or closing sentence: no gateway here; the tests stand one in.

## Pictures
- none: there is no live demo to take them from.

## Unsure
- none
