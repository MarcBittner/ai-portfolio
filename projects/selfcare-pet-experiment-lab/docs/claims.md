# Claims checked for this README

- "The call follows written rules." | src/pet_lab/engine.py:34 | pytest; ran readout at 200 to 20000 users per arm
- "Assignment needs no database." | src/pet_lab/engine.py:8 | read bucket
- "The same input gives the same numbers." | src/pet_lab/engine.py:36 | read readout; the generator is seeded by test name and seed
- "A repeated event is counted once." | src/pet_lab/engine.py:76 | local app: the repeated event was ignored
- "Six ideas are ranked, each with a cheap way to test it first." | src/pet_lab/data.py:49 | counted IDEAS: 6
- "At 2000 users per arm the reminder tone test says Keep running, the quest count test says Stop and the mood card says Hold." | src/pet_lab/engine.py:34 | local app at 2000 per arm
- "The six items for the reminder tone test" | src/pet_lab/data.py:40 | counted: 6
- "A variant for each of the four tests" | src/pet_lab/data.py:1 | local app Assign showed four
- "Sample size: from the usual two-sided 5 percent significance and 80 percent power, using each test's control rate and smallest lift of interest." | src/pet_lab/engine.py:13 | read required_n: the constants 1.96 and 0.84

## Not run

- The live address: the old one answers 404, so none is given.
- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
