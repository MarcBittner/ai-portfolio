# Claims

- "A rejected model answer is not used." | src/gate/engine.py:40 | live page Ask the model first: a wrong answer was rejected and the code answer shown
- "Code rereads the same segments the model was given." | src/gate/domain.py:125 | live page: bad proposal rejected; read verify()
- "The bold summary is written by code." | src/gate/domain.py:103 | read verify(): the summary comes from _summary(truth)
- "A missing amount stays missing." | src/gate/domain.py:146 | live page: remaining missing case asks for a call
- "Keep Active PPO, deductible partly met selected and press Run it. Under Pre-service steps the patient owes about $560.00 for a $1,200 outpatient MRI." | src/gate/domain.py:146 | live page step 1
- "Under Pre-service steps the patient owes about $560.00 for a $1,200 outpatient MRI." | src/gate/domain.py:154 | live page step 1
- "The estimate stops at $250.00, the out-of-pocket amount left." | src/gate/domain.py:146 | live page step 2

## Not run
- None.

## Pictures
- Pending: a later script takes docs/estimate.webp and docs/rejected.webp from the live address if they are not there.

## Unsure
- None.
