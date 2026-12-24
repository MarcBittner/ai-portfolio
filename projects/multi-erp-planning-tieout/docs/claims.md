# What backs the README

Each line: the sentence, where the code or test is, what was run.

- "The first screen says **Not ready**: $159,642.14 is held." | tests/test_api.py:146 | pytest -q tests/test_api.py; also summed from the four raw files with a separate script: 70,191.38 + 45,120.76 + 28,824.35 + 12,206.57 + 2,303.28 + 995.80
- "The top case is a history item without a SKU, which blocks four family totals." | src/tieout/data/F42119_FAMILY_P07P08.csv:13 | counted the FLR rows of customers 40160 and 40177, whose history holds W-FLR-09
- "$70,191.38 moves into the planning table." | tests/test_api.py:146 | pytest -q tests/test_api.py; the four FLR rows add up to 7,019,138 cents
- "At 24 a case the item sells for $1.89, against a list price of $3.89." | tests/test_api.py:146 | pytest -q tests/test_api.py; $45,120.76 / 23,880 eaches = $1.89
- "Three small cases stay held, 0.68% of value." | tests/test_api.py:146 | pytest -q tests/test_api.py
- "The file is refused because checksum, rows, quantity and amount miss the manifest." | tests/test_landing.py:28 | pytest -q tests/test_landing.py; pressed the button in the browser
- "The app compares the price per each with the list price and holds the item when it is under 60% or over 167%." | src/tieout/sql/02_silver.sql:32 | pytest -q tests/test_tieout.py
- "Control totals are in cases, so a wrong pack size passes them." | tests/test_tieout.py:32 | pytest -q tests/test_tieout.py
- "If one item in the history has no SKU, the row waits, because its share would land on other SKUs." | tests/test_split.py:56 | pytest -q tests/test_split.py
- "The item can't be left out or mapped to another family." | tests/test_api.py:168 | tried both rules; both were accepted before the fix and are refused now; pytest -q tests/test_api.py
- "Left-over eaches and cents go to the largest remainders, and the parts add up to the file line." | tests/test_split.py:80 | pytest -q tests/test_split.py; line 13 split by hand: 997 + 989 + 527 = 2,513
- "Choose **Calendar months** and West is divided by weekdays without a holiday calendar, and only July is complete enough to publish." | tests/test_api.py:47 | pytest -q tests/test_api.py
- "The last four results from the sample files stay in memory to answer faster." | src/tieout/main.py:118 | read the code; pytest -q tests/test_api.py
- "The same input gives the same run number." | tests/test_api.py:136 | pytest -q tests/test_api.py
- "**Limits:** 300,000 characters and 5,000 lines a file." | src/tieout/landing.py:13 | pasted 1,600,000 characters in the browser: refused with a sentence; 300,000 is MAX_TEXT in src/tieout/models.py
