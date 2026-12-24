# Where the numbers and strong words in the README come from

- "Up to the last good run there were 8." | tests/test_repair.py:142 | opened hospital_beds on a fresh sample and counted the rows of the list up to run 2027-03-02-06
- "In 80 of 80 rows `beds_available_staffed` is close to what the same hospital had before." | src/lakedesk/repair.py:50 | pressed Suggest the match on a fresh sample
- "A new column replaces a missing one when at least 80% of its rows sit near the same record's earlier values, 20 points ahead of the next column." | src/lakedesk/repair.py:13 | tests/test_repair.py, the tie and the wrong column
