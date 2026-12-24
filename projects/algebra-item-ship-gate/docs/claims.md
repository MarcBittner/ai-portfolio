# Claims checked
- "It says HOLD: only 0.4833 of 120 items pass the checker, and examples with their faults are listed." | src/shipgate/gate.py:34 | live demo Benchmark v1-templates: quality 0.4833, 120 items
- "The checker does not trust the answer key." | src/shipgate/items.py:101 | live demo listed wrong keys; read verify()
- "Model wording has a narrow check." | src/shipgate/wording.py:18 | live demo rejected two replies for dropped numbers; read check()
- "A failed model request counts." | src/shipgate/gate.py:55 | live demo reliability 0.5 with two rejected of 4
- "The verdict is a written rule." | src/shipgate/gate.py:57 | live demo HOLD and SHIP; read decide()
- "**Drift:** population stability index on seconds to answer. 0.1 or more is watch and 0.25 or more is alarm." | src/shipgate/learner.py:103 | literal
- "**Learner test:** on 1,000 synthetic events, AUC is 0.805 with skill and difficulty only, and 0.875 with mobile signals added." | src/shipgate/learner.py:70 | live demo next item: 0.805 and 0.875
- "**Privacy:** the learner values you type are used for one request and not saved." | src/shipgate/api.py:60 | read next_item()
- "**Cost:** tokens times an assumed price of $0.0006 per 1,000." | src/shipgate/gate.py:17 | literal

## Not run
- Run it: pip install -e and uvicorn not run; tests ran with PYTHONPATH=src in a shared venv.

## Pictures
- Pending, added by script.

## Unsure
- None.
