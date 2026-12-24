# What backs the README

- "**Score as written** is 100, **Score you can back up** is 82." | src/core/score.ts:96 | By hand: five needs at 3 points and two nice-to-haves at 1 make 17. Without Airflow it is 14 of 17, which is 82.35. The first screen in the browser shows 100 and 82.
- "Both scores are now 82, because the resume has no Airflow." | src/core/score.ts:96 | Browser walk at 1360 and 390 px: both red lines replaced with the suggested wording, both scores read 82 and Airflow reads "not in your resume".
- "It is refused: 2 lines say more than the resume does." | test/api.test.ts:44 | Test "refuses a resume that says too much, and takes it once the lines are fixed".
