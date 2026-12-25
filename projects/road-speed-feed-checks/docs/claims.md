# Claims in the README and what backs them

- "One bad hour does not hold up the morning." | src/roadfeed/pipeline.py:49 | started the app: 4 held, 5 published, 114 of 144 quarter hours measured
- "A person picks the fix, and the checks run again." | src/roadfeed/pipeline.py:74 | ran the full table of 4 faulty batches by 5 fixes: each wrong fix stayed held
- "The unit check compares the feeds with each other." | src/roadfeed/pipeline.py:59 | put two of the three 7:00 feeds in km/h: the good feed was held and the two wrong ones passed, which the README says
- "Too few vehicles means no published speed." | src/roadfeed/pipeline.py:109 | tests/test_pipeline.py; 1st St south at 07:15 shows "too few vehicles"
- "The Spark job is held to the same answer." | tests/test_spark.py:45 | both Spark tests passed here on local Spark
- "**River Pkwy east** has a published speed of 35.1 mph." | src/roadfeed/pipeline.py:94 | read off the live page at 07:15 after step 2
- "Without checks it would be 46.3 on a 45 mph road, because one feed sent km/h." | src/roadfeed/data.py:90 | read off the live page at 07:15 after step 2
- "Both layouts find the same 146 rows." | src/roadfeed/storage.py:37 | ran the query for River Pkwy west at 8: 146 rows in both
- "Needs python3 to be Python 3.11 or 3.12." | pyproject.toml:9 | requires-python is >=3.11,<3.13; install and tests run on 3.11 and on 3.12, refused on 3.13

## Not run

- None. The four steps were clicked through on the live address, and the commands were run in a copy on Python 3.11.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the page as it opens, with the four figures and the table of nine batches, four held.
- `docs/after.webp`: step 3, the 07:15 speeds with the "No checks" column and River Pkwy east marked.
