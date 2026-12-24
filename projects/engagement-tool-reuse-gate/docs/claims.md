# What backs the README

- "The model cannot approve." | src/reusegate/verdict.py:31 | the model's phrases reach `judge` only as findings, and a finding can only block. `tests/test_fix.py` gives a clean text with forbidden terms and gets the code `never`
- "The first workflow says **Do not share it yet**: 9 places lead back to the client." | tests/test_app.py:39 | counted by hand in the sample: 4 names, 3 figures, 1 worked-out figure, 1 quote. The guided path test checks each kind
- "One is a margin of 18.2%, which is the client's EBITDA divided by its revenue." | tests/test_scan.py:4 | by hand: 75.1 / 412.6 = 18.202%
- "No name is left, yet the description still fits 1 of 123 companies." | src/reusegate/market.csv:90 | by hand: 5 pet retailers in the Pacific Northwest, 2 of them family-owned, with 25 and 143 sites. Only 143 is within 15% of 140
- "It gives up the ownership and the number of sites, and now 5 companies fit." | src/reusegate/market.csv:56 | by hand: the 5 pet retailers in the Pacific Northwest are in lines 56, 89, 90, 114 and 124
- "Drops the fewest clues until at least 5 companies fit, and lists the companies it counts" | tests/test_scan.py:120 | two small cases worked out by hand, for one clue and for two
