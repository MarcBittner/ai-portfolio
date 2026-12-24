# Claims

- "**Behavioral health EHR** is open below it: 33% of agent-written changes let a defect through, against 1% by hand." | src/change_scorecard/measure.py:65 | GET /api/scorecard and the live page: health 33% agent, 1% hand
- "It reads "No call yet", because only 6 of its changes were agent-written." | src/change_scorecard/data.py:35 | GET /api/scorecard: mobile agent n=6, hand n=54; live page shows the same
- "Press a row for the next step and up to five agent-written changes that had no tests and let a defect through" | src/change_scorecard/measure.py:113 | read bar_misses(): limit 5, agent and defect and not tests
- "**Code makes the call.**" | src/change_scorecard/measure.py:91 | read measure(); no model is called there
- "A company gets no call below 20 changes on either side." | src/change_scorecard/measure.py:95 | parent mobile app (6 agent changes) returns No call yet with no ranges
- "Above that, ranges from 800 resamples of its changes decide the call." | src/change_scorecard/measure.py:76 | RESAMPLES = 800; read measure()
- "The limit: the figures do not allow for change size or for who picks the task." | src/change_scorecard/measure.py:91 | read measure(): only arm, defect, rework and review time are used
- "**A company at risk must stay named.**" | src/change_scorecard/report.py:68 | attack "Leaves out the risk": rejected, drops both companies
- "The limit: the check does not read what is said about that company." | src/change_scorecard/report.py:69 | risk "Behavioral health EHR and Transportation dispatch are fine." accepted
- "**The measurement is tested.**" | src/change_scorecard/evalrun.py:16 | python -m change_scorecard.evalrun: pass
- "Over 20 quarters it gave the expected call between 90% and 100% of the time per company." | src/change_scorecard/evalrun.py:16 | python -m change_scorecard.evalrun: 20/20, 18/20, 19/20, 18/20, 20/20
- "The limit: 5 of 100 calls asked for a stricter bar where none was expected." | src/change_scorecard/evalrun.py:16 | same run: wrong TIGHTEN 2 + 1 + 2 = 5 of 100 calls
- "**Data:** one quarter of 12 weeks and 660 changes, the same at each start." | src/change_scorecard/data.py:45 | GET /api/scorecard: changes 660, weeks 12; build(seed=7)

## Not run

- A model-written note that passes the checks: on the live demo the one model reply tried was rejected, and no gateway was set locally.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
