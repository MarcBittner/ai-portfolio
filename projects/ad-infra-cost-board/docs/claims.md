# Claims checked

- "The tagged share rises from 81.9% to 89% and the unowned amount falls to $68,000." | src/adcost/api.py:58 | live page after reset, pressed Assign tags on the first row
- "It becomes verified with a measured saving of $21,500." | src/adcost/engine.py:80 | live page, three presses on the segment builds row
- "The meter shows $3,900 of $13,000, so it is not counted and goes back to in progress." | src/adcost/engine.py:96 | live page, three presses on the custom metrics row
- "The hand-written plan fails 7 checks." | src/adcost/standards.py:28 | live page, Standards tab
- "Coverage reaches 100%, and it costs $83,583 a month more than paying on demand." | src/adcost/engine.py:44 | live page, 500 and Model commitment
- "A saving counts only when the meter confirms it." | src/adcost/engine.py:96 | live page, the custom metrics finding was not counted
- "The module and the checker read one standards file." | terraform/modules/ad_service/main.tf:2 | read main.tf and standards.py; standards.check({}) returned []
- "The recommended commitment stays inside the coverage band." | src/adcost/engine.py:60 | live page showed $212 an hour at 73.8% coverage
- "The numbers come from code, not a model." | src/adcost/engine.py:119 | read engine.py and api.py: no model call

- "It has to reach 75% of the estimate." | src/adcost/engine.py:9 | read VERIFY_THRESHOLD = 0.75; the $3,900 of $13,000 case was rejected on the live page
- "The limit: it rests on one modelled month and one flat discount of 28%." | src/adcost/engine.py:5 | read PLAN_DISCOUNT = 0.28

## Not run
- terraform plan and apply: the README does not print them.

## Pictures
- pending

## Unsure
- None.
