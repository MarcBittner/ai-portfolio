# Claims

- "A model answer is used only if its cause, event ids and fix match what the rules find in the events." | src/gate/domain.py:120 | live bad proposals rejected; live Ask the model first: bad reply fell back
- "Its written message is mostly free text, so it can still be wrong." | src/gate/domain.py:123 | engine.check with message "Your DNS is broken.": accepted
- "When more than one rule matches, the code checks authentication first, then the allow list, the webhook, the loop guard and suppression." | src/gate/domain.py:22 | read ORDER and truth()
- "A message with a plain email address such as a@b.com that is not in the timeline is rejected." | src/gate/domain.py:128 | engine.check with a@b.com: rejected; live bad proposal rejected
- "Domain names and unusual address forms are only partly checked." | src/gate/domain.py:127 | engine.check with othercustomer.com: accepted
- "Six invented message timelines" | src/gate/domain.py:60 | live case list
- "Six hand-written wrong answers you can send to the checker" | src/gate/domain.py:140 | pressed all six live: rejected
- "Runs the six cases and six wrong answers and shows each result" | src/gate/evaluate.py:13 | live Eval 12/12
- "The five causes are failed sender authentication, a blocked sender, a failing webhook, an auto-reply pause and a suppressed recipient." | src/gate/domain.py:15 | read the code
- "After 200 runs, two people using it at once can approve each other's run." | src/gate/api.py:63 | read: run ids repeat after 200

## Not run

- none

## Pictures

pending

## Unsure

- none
