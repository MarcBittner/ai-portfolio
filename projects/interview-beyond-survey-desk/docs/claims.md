# Claims and where they are checked

- "Choose Profit comes first: 21.6% say it after the survey, 5.9% before it." | src/beyondsurvey/ledger.py:72 | worked out again from the saved coded table with a separate short script: weighted share of interviews with said_money = own and ticked_money = 0, by order, gives 21.6 and 5.9
- "A plain count says 7 of the 9 reasons in the survey are something only the interview found." | tests/test_api.py:37 | the test holds 7, 5, 4 and 2 for the four steps
- "Counted falls from 336 to 335." | tests/test_api.py:60 | pressed on the page: the group button went from 336 to 335 and back
