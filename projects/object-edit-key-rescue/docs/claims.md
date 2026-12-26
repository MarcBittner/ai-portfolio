# Claims in the README

- "With a row number as key, 29 of 30 edits would show on the wrong object after the merge, and 22 already do." | tests/test_api.py:25 | guided path in the test and on the page; e030 by hand: L-0039 is 4500190 / 20 in the build of 5 March 02:00 and 4500163 / 50 in the branch
- "The transform gives the same keys as the app." | tests/spark_parity.py:44 | run by hand with pyspark 3.5 and Java: 53 keys the same, 12 edits judged alike, a blank part gives no key
- "Press the button that adds the 2 **edits made since**." | src/editrescue/samples/number-late.csv:2 | two rows in the file; the button on the page turns 30 edits into 32
- "The steps that move the edits, and why six stay behind" | tests/test_api.py:34 | the test asks for 26 moved of 32 edits, so six stay; counted in the picture
