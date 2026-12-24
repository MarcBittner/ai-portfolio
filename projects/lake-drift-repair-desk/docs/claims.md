# Where the numbers and strong words in the README come from

- "Up to the last good run there were 8." | tests/test_repair.py:136 | opened hospital_beds on a fresh sample and counted the rows of the list up to run 2027-03-02-06
- "In 80 of 80 rows `beds_available_staffed` is close to what the same hospital had before." | tests/test_repair.py:138 | pressed Suggest the match on a fresh sample
- "A new column replaces a missing one when at least 80% of its rows sit near the same record's earlier values, 20 points ahead of the next column." | src/lakedesk/repair.py:11 | tests/test_repair.py, the tie and the wrong column
- "The other one is in 0." | tests/test_repair.py:138 | counted again in plain Python over the sample files: 80 rows fit beds_available_staffed, 0 fit beds_available_licensed
- "The list now names 10 hospitals." | tests/test_repair.py:144 | counted the rows under 5 beds in run 2027-03-02-18 in plain Python, and pressed the path to its end
