# Claims

- "At 200 cases version A scores 62.5% and version B 85.0%, and the verdict is that B is better." | src/abl/experiment.py:14 | local app: Support inbox triage
- "Versions are compared case by case." | src/abl/stats.py:40 | local app
- "The verdict needs an exact McNemar test below 0.05 and a paired bootstrap interval that excludes zero." | src/abl/stats.py:62 | local app: 20 cases gave no significant difference
- "The page estimates the cases needed to confirm the gap at 80% power." | src/abl/stats.py:42 | local app: about 42 at 20 cases
- "The limit: the estimate uses the gap just seen, which is noisy when cases are few, and a zero gap gives none." | src/abl/stats.py:42 | read of cases_needed
- "Two classifiers trained on different data are compared on 200 fresh datasets per idea, and the check fails above a 15% false alarm rate." | src/abl/evaluate.py:17 | local app: rates 8.5, 9.0, 6.0%, gate passed
- "Replies with no label or two labels, and failed calls, are scored wrong." | src/abl/llm.py:30 | pytest tests/test_llm.py
- "Up to 6 messages where A and B differ" | src/abl/experiment.py:27 | local app
- "Accuracy with intervals, the verdict, and up to 6 messages where A and B differ" | src/abl/experiment.py:27 | local app
- "A slider from 10 to 400 cases" | src/abl/experiment.py:8 | local app
- "Model calls: each reply is capped at 6 tokens, with four requests at a time." | src/abl/llm.py:17 | read of the code
- "Six runs are allowed per visitor address, taken from a request header that a caller can change." | src/abl/api.py:56 | read of the code

## Not run

- a real model call: no gateway here
- no hosted demo: the steps ran on the local app

## Pictures

- pending

## Unsure

- none
