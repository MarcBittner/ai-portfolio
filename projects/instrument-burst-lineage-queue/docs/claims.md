# Claims

Local app in a clean virtual environment, walked with Playwright. `python -m pytest -q`: 8 passed. `python -m burstlab.evaluate`: all classes passed. A stub model server was used for the null reply.

- "It runs the burst by itself: 1,200 instrument results plus 40 user requests, with nothing lost or duplicated." | src/burstlab/queue.py:55 | Page load: 1240 sent, 0 lost, 0 duplicates.
- "You see 19 results lost, 48 duplicates and users waiting 144 seconds at the 95th percentile, each with a cause and fix." | src/burstlab/queue.py:182 | Pressed the button on the local app; got these figures.
- "The lab filter runs before the model." | src/burstlab/api.py:74 | Read ask().
- "With no readable records, the model is not called." | src/burstlab/ai.py:44 | Read answer(); test_other_labs_records_never_reach_the_model passed.
- "It must cite a record in the trace." | src/burstlab/ai.py:21 | Read check_answer(); checks passed.
- "Its digits must appear in the cited records." | src/burstlab/ai.py:28 | Read check_answer().
- "It is held back if it states a digit the findings do not, or shares no number with one of them." | src/burstlab/ai.py:66 | Read check_note().

- "A record id such as R-210 from outside it holds the answer back." | src/burstlab/ai.py:21 | Read check_answer(); checks passed.
- "A wrong sentence can pass when its citations and digits look right." | src/burstlab/ai.py:18 | Read check_answer().

- "with bad files set aside, a database error or bad file is retried with a growing delay, and set aside if it fails on the fifth try or later." | src/burstlab/queue.py:75 | Read run().

## Not run
- The live address: this session's network refuses it.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
