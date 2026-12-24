# Claims and what was run

- "The agent may buy Offer E for $32.71." | tests/test_check.py:30 | by hand: size 140 at ¥229, tax and shipping included, 229 / 7 = 32.714
- "Now Offer D costs $29.26 and may be bought." | tests/test_check.py:118 | by hand: ¥159 - ¥20 coupon + ¥38 shipping + 20% of ¥139 = ¥204.80, / 7 = 29.257
- "Rules in `facts.py` read seven conditions from the listing." | src/listingcheck/check.py:35 | counted the entries of LABELS: water, down, size, color, total, arrival, returns
