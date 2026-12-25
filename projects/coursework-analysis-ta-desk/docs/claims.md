# Claims checked

- "The measures are plain code." | src/tadesk/analysis.py:50 | analysed the sample text on the live page; a text with a name, a street and a spelled-out email address gave no personal data
- "The rubric suggests, and the assistant decides." | src/tadesk/grading.py:19 | replaced a submission with negated sentences; all four criteria still scored met
- "Feedback is checked before release." | src/tadesk/grading.py:83 | live page: added a bad quote and "obviously", both reported; curly quotes, "forty", a name and "500" passed
- "A model may reword, and its text must pass that check." | src/tadesk/api.py:66 | pressed Reword with a live model on the live page; the line under the buttons named the model and said it passed
- "Data | A Python module with three assignments and six submissions" | src/tadesk/data.py:39 | counted the entries; the live class table listed six students
- "A Python module with three assignments and six submissions" | src/tadesk/data.py:39 | same

## Not run

- Docker build.
- A gateway that returns an error, against the local copy; only the no-gateway path was run.

## Pictures

- pending: added later by a script.

## Unsure

- none
