# Claims

- "Listed gaps stop the review." | src/launch_desk/api.py:48 | POST /api/review with the broken sample: problems, no score
- "an empty table is accepted and scores 100." | src/launch_desk/api.py:48 | POST /api/review with an empty plan: 100, go
- "The score shows its deductions." | src/launch_desk/review.py:125 | live page: "Why this confidence" list
- "Health comes from progress and dependencies." | src/launch_desk/review.py:84 | live week 6 review
- "Blocked or 25 points behind is red. 10 points behind, or waiting on a slipping milestone, is amber." | src/launch_desk/review.py:8 | read constants and rules
- "Score bands: 80 or more is "go", 55 to 79 is "go with conditions" and lower is "not ready"." | src/launch_desk/review.py:10 | read BANDS
- "The review uses rules, with no model." | src/launch_desk/review.py:68 | read assess(); no gateway in the code
- "Eight milestones get start and end weeks, the critical path is marked and launch lands in week 16." | src/launch_desk/data.py:1 | live step 1
- "Confidence is 24 out of 100 and launch is forecast for week 20." | src/launch_desk/data.py:13 | live step 2
- "The score is 100 and reads "go"." | src/launch_desk/data.py:33 | live step 4

## Not run

- `./run.sh setup` cannot make a pip environment on this machine; the same environment was made with `uv`, and `./run.sh test` and `./run.sh serve` were run in it.

## Pictures

Pending.

## Unsure

None.
