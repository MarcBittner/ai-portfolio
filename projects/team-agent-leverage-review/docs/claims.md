# Claims

- "Code computes the verdicts and numbers, and the model is only asked to reword the brief." | src/leverage_review/llm.py:28 | live demo Write with the model: reply rejected, code brief shown
- "A brief that cites another engineer's pull request is rejected." | src/leverage_review/brief.py:105 | live demo Try to break the checks: PR-101 rejected
- "Numbers in a reply are checked against a list built from that engineer's figures." | src/leverage_review/brief.py:109 | live demo: 52 and 50 rejected; "fifty percent" through validate passed
- "On a no-change verdict, the reply is searched for words such as "saves" and "faster"." | src/leverage_review/brief.py:8 | validate: "It makes you faster." rejected, "The agent makes you quicker." accepted
- "Runs the measurement over 10 random teams and counts correct verdicts by class" | src/leverage_review/evalrun.py:8 | live demo Eval: SAVES 27/30, REWORK OFFSET 9/10, NO CHANGE 10/10, TOO LITTLE 20/20
- "In the **Engineer** list pick Marcus T.: merges are 39% faster, but 48% need a follow-up fix against 20%." | src/leverage_review/measure.py:52 | live demo, Marcus T.

## Not run

None of the Try it steps.

## Pictures

Pending.

## Unsure

Nothing.
