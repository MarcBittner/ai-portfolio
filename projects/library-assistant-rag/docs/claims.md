# Claims

- "A missing citation is added by code." | src/libassist/verify.py:25 | live: model cited nothing, top article added
- "Code decides, the model phrases." | src/libassist/engine.py:40 | live guided questions; pytest 25 passed
- "Figures are compared with the sources." | src/libassist/verify.py:13 | live: simulated wrong answer replaced
- "Whether to answer, escalate or refuse, and which articles to use, are decided by code." | src/libassist/engine.py:40 | read decide and ask
- "Among other things, the eval fails if disposition accuracy drops below 0.9, the top article is right below 0.85 of the time, or a planted error goes uncaught." | src/libassist/evaluate.py:14 | python -m libassist.evaluate: gate PASS

- "Scores 56 labelled cases without a model" | src/libassist/data/cases.txt:2 | python -m libassist.evaluate: 40 + 8 + 8 cases

## Not run

- The server was not started on port 8080 here; tests and eval ran, the steps were done on the live address.

## Pictures

pending
