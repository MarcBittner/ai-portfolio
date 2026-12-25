# Claims

Paths are inside this project. "Run copy" is a copy of the project installed with `pip install -e ".[dev]"` on Python 3.13.

- "Code decides pass or fail, not the model being tested." | src/lessonstudio/engine.py:13 | live: built the lesson from samples, each check showed its reason
- "The answer "Dana Lee March 3" passes the first meeting input." | src/lessonstudio/engine.py:16 | run copy: scored that answer, all checks passed
- "Numbers missing from the input are flagged by comparing digits." | src/lessonstudio/engine.py:27 | live: the sample with June 15 failed with "new number: 15"
- "The limit: three of the seven inputs have this check, "the fifteenth of June" passes, and so does a number reused from the input." | src/lessonstudio/data.py:30 | counted the checks by input; run copy: "fifteenth of June" passed
- "The lesson and newsletter item say how many inputs were tested and where the answers came from." | src/lessonstudio/engine.py:53 | live: both showed the scope line with sources
- "The limit: the video script does not, and the source is what the browser sends, not proof." | src/lessonstudio/engine.py:66 | live: read the video script; the source field is part of the request body
- "The claim check flags words from a list and numbers missing from the scope line, input names and check results." | src/lessonstudio/engine.py:90 | live: "never" and "saves" flagged
- "The limit: it reports only the first certainty word and the first speed, cost or ranking word in a sentence." | src/lessonstudio/engine.py:5 | run copy: "It is infallible." and "It is right all the time." were not flagged
- "It reports 5 of 7 checks passed." | src/lessonstudio/engine.py:53 | live: 5 of 7

## Not run

- Docker build: no Docker here.
- A local live run against a gateway: the live step was run on the live address only.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
