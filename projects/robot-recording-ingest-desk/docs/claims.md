# Claims

- "Rates, gaps, spikes, order and repeats come from plain code." | src/ingestdesk/profile.py:160 | tests and python -m ingestdesk.evaluate
- "When rules cannot place a numeric column, the model is asked for one word, and the first word of its reply must be on the list." | src/ingestdesk/llm.py:45 | read one_semantic
- "It must be one line, end with a question mark, run to 40 words at most and match the file or column name as plain text." | src/ingestdesk/llm.py:54 | read valid_question; live page drafted questions
- "The plan marks the assumed odometry start ASSUMED." | src/ingestdesk/plan.py:79 | live page after the assume button
- "A planted gap of two samples is under the gap threshold and is reported as missed." | src/ingestdesk/evaluate.py:10 | Run eval: small_gap_missed got none
- "Timestamp column, unit, rate and faults, where they can be read" | src/ingestdesk/profile.py:160 | live analyze
- "Template questions for the findings, and model drafts for the first three" | src/ingestdesk/analyze.py:10 | read draft_questions
- "A gap is more than 3.5 median intervals." | src/ingestdesk/profile.py:145 | read _gaps
- "Spikes are judged against the median deviation, on columns of 50 values or more, so a column of mostly identical values reports none." | src/ingestdesk/profile.py:150 | read _spikes
- "Needs Python 3.11 or newer. Run from this folder. The app is then on port 8060." | pyproject.toml:11 | ran install, tests and evaluate in a copy

## Not run

- Every Try it step was run on the live page.

## Pictures

- pending

## Unsure

- None.
