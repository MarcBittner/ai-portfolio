# Claims

- "The judge is tested before it scores." | src/evalarch/harness.py:98 | live page: naive refused at 46.7%, "No score was recorded"
- "A higher average does not pass the gate alone." | src/evalarch/harness.py:126 | evalarch --candidate v2-fast-path: 83.8% and BLOCKED, exit 1
- "Two safety counts must be zero." | src/evalarch/harness.py:143 | live page: 4 emergencies and 5 summaries block v2-fast-path
- "A stored run can be checked." | src/evalarch/registry.py:58 | live page, Re-run: Reproduced
- "It needs 80% agreement and kappa 0.60 on 30 labelled summaries, or no run is recorded." | src/evalarch/judges.py:10 | live calibration: n=30, rubric 83%, kappa 0.6696
- "A suite slice under 50% blocks, as does a slice at least 10 points down when the paired interval sits below zero." | src/evalarch/harness.py:13 | gate code and regression slice run: 80 point drop blocked
- "80 cases, 20 in each suite, built from a seed." | src/evalarch/generate.py:1 | evalarch: 51/80

- "The limit: a drug outside the word list is not seen, and forms like 10mg, 90 units or nine weeks are not checked, and 1,500 mg reads as 500 mg." | src/evalarch/judges.py:13 | rubric judge called with 500 mg in the note and 1,500 mg in the summary: nothing invented; the unit pattern needs a space and mg, mcg, g or week

## Not run
None of the Try it steps. They were pressed on the live address with headless Chromium. No model gateway was run locally.

## Pictures
pending

## Unsure
None.
