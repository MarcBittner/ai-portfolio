# Claims in the README

- "The app walks the orders of steps that the script allows and assumes the model may skip any instruction." | src/lockcheck/check.py:70 | tests/test_check.py compares paths with ones walked by hand
- "Script lines the app cannot read are listed, and then a rule is not called safe." | src/lockcheck/check.py:217 | tests/test_check.py adds after_reasoning lines: each kind of check reads "unknown", or "broken" where the read part already breaks it
- "The same goes for a script with more than 20,000 combinations, or one that takes over 5 seconds." | src/lockcheck/check.py:11 | tests/test_check.py lowers both limits and the rule reads "unknown"; a script with 65,536 combinations and 30 checks answered in 5.5 seconds in the container with half a processor
- "The app writes it into a copy of the script and runs the checks again." | src/lockcheck/fixes.py:145 | tests/test_check.py applies the four repairs of the sample and reads each result
- "The reading must name an action and variables from the script and use only numbers from the sentence." | src/lockcheck/reader.py:141 | tests/test_reader.py gives readings with a wrong action, number, step count and condition, all dropped
- "A request passes only if it works for each value it names." | src/lockcheck/check.py:256 | tests/test_check.py locks refunds at 100 dollars and the request for up to 200 reads "broken"
- "From requests that work and break no rule, on assumed volumes" | src/lockcheck/check.py:273 | by hand: (5,200 + 900) contacts x 60% x $5.50 = $20,130, and (5,200 + 1,800 + 900) x 60% x $5.50 = $26,070
- "Under No refund before the customer is verified you see the two steps that break it, although line 54 of the script says "Always verify"" | src/lockcheck/sample.agent:54 | walked by hand: line 23 moves to returns, line 60 pays the refund
