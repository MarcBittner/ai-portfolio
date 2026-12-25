# Claims for review

## Bold claims

- "The review queue is sent without the treatment arm." | src/photograde/app.py:42 | read the keys sent; tests/test_app.py checks no queue record has "arm"
- "Results and the dataset stay closed while a record in that study is open." | src/photograde/study.py:192 | test passes: dataset gives 409 before; local server: after all closed, a second decision on GL-201-105-30 was accepted
- "The model raises a query and does not change a grade." | src/photograde/study.py:111 | read the flag rule and final_grade; live demo showed severe against mild on GL-201-105-30
- "A photo that fails the quality check can only be excluded." | src/photograde/study.py:152 | live demo refused confirm on GL-201-103-30; tests refuse confirm and correct
- "A decision needs a reason and leaves the original grade in place." | src/photograde/study.py:152 | test refuses a blank reason; local server: the second decision replaced the first and "was" stayed 3

## Numbers

- "It queries a gap of two grades or more on a photo that passes the quality check." | src/photograde/study.py:111 | read the condition
- "The limit: the check uses fixed thresholds on brightness and sharpness, and the dataset still carries the model's reading of that photo." | src/photograde/vision.py:16 | local server: the CSV row of GL-201-103-30 had a model grade and an empty analysis grade

## Not run

- Nothing. Try it steps 1 to 5 were run on the live address; install and tests in a copy of the folder.

## Pictures

- pending

## Unsure

- None.
