# Claims

Paths are inside this project. "Run copy" is a copy of the project installed with `pip install -e ".[dev]"` on Python 3.13.

- "The models are tested on later months than they learned from." | src/pd_review/build.py:46 | read the splits; the page shows train 2023-01 to 2024-03, calibrate 2024-04 to 2024-07, test 2024-08 to 2024-12
- "The first 15 months train them, the next 4 adjust their probabilities and the last 5 test them." | src/pd_review/data.py:6 | month ranges read from the live page as above (15, 4 and 5 months)
- "The protected group is not an input to these models." | src/pd_review/build.py:19 | printed the three feature lists in the run copy; none holds group
- "The limit: another input can stand in for it, which challenger B shows, and the current model itself scores 0.789 on that ratio." | src/pd_review/metrics.py:46 | printed the champion ratio in the run copy and read it on the live page: 0.789; challenger B reads 0.601
- "The decision comes from four limits in code." | src/pd_review/review.py:14 | pressed both challenger buttons live; A passes four rows, B fails the fair-lending row
- "Seven inputs are held to one direction." | src/pd_review/data.py:10 | swept each input over 30 random applicants in the run copy; the seven constrained inputs did not move the wrong way, monthly income, loan amount and term moved both ways
- "It says PROMOTE TO SHADOW, with four passing checks." | src/pd_review/review.py:27 | read the gate on the live page
- "The table below shows it approving 44.7% of applicants against 32.9% for the current model, at a similar bad rate." | src/pd_review/build.py:90 | live table: approval 44.7 against 32.9, bad rate of approved 5.73 against 5.78
- "The model ranks risk a little better than A, but its fair-lending ratio is 0.601, under the limit of 0.80." | src/pd_review/build.py:93 | live page: Gini 0.59 against 0.5741, ratio 0.601
- "Both models score the same 3,000 extra invented applications, and the table counts where they differ." | src/pd_review/review.py:52 | pressed Run shadow batch live: 3000 applications, 477 only challenger, 94 only champion
- "All three models decline, each listing its main reasons." | src/pd_review/review.py:34 | pressed Stretched borrower and Score applicant live: three declines with reasons

## Not run

- Docker build: no Docker here.
- `python3 -m venv .venv` and the block after it were run in the run copy; the port was 8080 and /health answered.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
