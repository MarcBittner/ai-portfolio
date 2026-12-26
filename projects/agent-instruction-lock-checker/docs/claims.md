# Claims in the README

- "The app walks the orders of steps that the script allows and assumes the model may skip any instruction." | src/lockcheck/check.py:47 | tests/test_check.py compares paths with ones walked by hand
- "The same goes for a script with more than 20,000 combinations." | src/lockcheck/check.py:10 | tests/test_check.py lowers the limit and the rule reads "unknown"
- "The reading must name an action and variables from the script and use only numbers from the sentence." | src/lockcheck/reader.py:102 | tests/test_reader.py gives readings with a wrong action, number and condition, all dropped
- "Worth" | src/lockcheck/check.py:233 | by hand: 6,100 contacts x 60% x $5.50 = $20,130, and 7,900 x 60% x $5.50 = $26,070
- "Under No refund before the customer is verified you see the two steps that break it, although line 54 of the script says "Always verify"" | src/lockcheck/sample.agent:54 | read in the sample and on the page
