# Claims

- "The listed facts are shared ones and the asker's own." | src/gate/domain.py:76 | read the prompt builder; live Ask the model first cited visible ids only
- "Hidden values are left out of the model request." | src/gate/domain.py:76 | read the prompt builder
- "A model answer is shown as its own only if it cites the newest visible entries and gives their values." | src/gate/domain.py:96 | live bad proposals with stale value and invented id rejected
- "Its sentence is not compared with those values, so the wording can state a different number." | src/gate/domain.py:99 | engine.check with answer "You have 1 dollar.": accepted
- "An `answer` field with the words \"student loan balance\", spaced like that, is rejected when that fact is hidden." | src/gate/domain.py:102 | live bad proposal: rejected
- "Some other spellings and hints, such as \"Sam owes money on a loan\", get through." | src/gate/domain.py:102 | engine.check with a reworded loan answer: accepted
- "Five invented questions, each with a fixed asker" | src/gate/domain.py:38 | live case list
- "Five hand-written wrong answers you can send to the checker" | src/gate/domain.py:120 | live Bad proposals panel
- "Runs the five cases and five wrong answers and shows each result" | src/gate/evaluate.py:13 | python -m gate.evaluate 10/10
- "Facts: eight entries written in the code, each with an owner, a date and a source." | src/gate/domain.py:15 | read the code
- "a reply whose content is null or a wrongly typed field can make the request fail instead of falling back." | src/gate/domain.py:95 | read: unhashable cite raises TypeError, not caught in engine.py

- "After 200 runs, two people using it at once can approve each other's run." | src/gate/api.py:63 | read: run ids repeat after 200


## Not run

- none

## Pictures

pending

## Unsure

- none
