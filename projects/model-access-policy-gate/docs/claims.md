# Claims checked for the README

- "A model only proposes." | src/maccess/api.py:86 | live: Approve on a blocked change answered 409 with reasons; tests pass
- "A fix may not relabel the data to pass." | src/maccess/domain.py:152 | live risky change: data class, quota, logging and fallback rules FAIL
- "A model gets at most two tries." | src/maccess/kit.py:61 | read propose(); live model answer shown blocked
- "Cost is judged on the failover path too." | src/maccess/domain.py:79 | live: finding names the worst case on the failover path
- "It works without a model." | src/maccess/kit.py:61 | ./evaluate with no gateway; live rule planner button
- "Patient data rule: it may go only to a provider with a signed agreement that is hosted in the US" | src/maccess/domain.py:72 | read eligible(); python -m maccess.evaluate
- "Four sample requests and a form you can edit" | src/maccess/domain.py:35 | live page shows four buttons

## Not run
- serve with a gateway set: none available here; the live demo was used for the model step.

## Pictures
- pending

## Unsure
- none
