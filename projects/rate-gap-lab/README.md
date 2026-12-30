# Rate gap lab

Agents did the same tasks in two settings and did something risky more often in one. This tool checks whether the gap holds: each rate with its interval, an exact test adjusted for the number of outcomes, a check that redraws whole tasks, a correction for a grader that makes mistakes, and the number of runs the next study needs.

The example trials are made up. Plain Python 3.11, no packages.

Run: `python3 server.py`, then open http://localhost:8080. Tests: `bash ci.sh`.

Input: a CSV with `task,condition` and 1 to 4 outcome columns of 0 or 1, two conditions, at most 5,000 rows. Nothing sent is stored.

Limits: the grader correction assumes the same error rates in both settings. The run count assumes independent runs.
